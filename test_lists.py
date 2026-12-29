from build import *
from unittest.mock import patch
import unittest

class Lists(unittest.TestCase):
    def test_lists(self):
        gh=[dict(id="A",sponsorEntity={"login":"Lee"},privacyLevel="PUBLIC",isOneTimePayment=True,createdAt="2026-01-02",tier={"monthlyPriceInCents":500})]
        gh+=[dict(gh[0],id="B",privacyLevel="PRIVATE",sponsorEntity={"login":"Private"})]
        bmc=[("coffee:1","coffee:Jan","Jan","2026-02-04",Decimal("7.50"),"EUR")]*2
        now=dt.datetime(2026,2,7,tzinfo=dt.timezone.utc)
        result=rank(itertools.chain(sponsor_rows(gh,{},now), bmc),now,{},{"EUR":"1.2"})
        self.assertEqual(result,{"schema":1,"period":"2026-02","month":["Jan"],"all":["Jan","Lee"]})
        self.assertEqual(rank(itertools.chain(sponsor_rows(gh,{},now), bmc),now,{"coffee:Jan":["gh:Lee","Lee"]},{"EUR":1})["all"],["Lee"])
        with self.assertRaises(KeyError):rank(itertools.chain(sponsor_rows(gh,{},now), bmc),now,{},{})
        gh.append(dict(gh[0],id="C",isOneTimePayment=False,isActive=True,createdAt="2025-12-05T10:00:00Z"))
        self.assertEqual([r[3][:10] for r in sponsor_rows(gh,{},now)],["2026-01-02","2025-12-05","2026-01-05","2026-02-05"])
        gh[-1]["isActive"]=False
        self.assertEqual(len(list(sponsor_rows(gh,{},now))),2)
        data={"payments":[dict(id="t",paid=True,login="Lee",date="2026-02-01",usd=10)]}
        self.assertEqual(rank(itertools.chain(sponsor_rows(gh,data,now), bmc),now,{},{"EUR":1})["month"],["Lee","Jan"])
        self.assertEqual(len(rank([(str(i),str(i),str(i),"2026-02-04",Decimal(i),"USD") for i in range(1,25)],now,{}, {})["month"]),10)
    def test_public_named_and_anonymous(self):
        row = dict(id=1,stamp=1769904000,amount="5",currency="USD",refunded=0,anonymous=0)
        page = dict(schema=1,receipts=[row,dict(row,id=2,anonymous=1),dict(row,id=3,refunded=1)])
        ledger = dict(coffeeNames={"1":"Demo","2":"Never","3":"Refund"},
                      coffees=[dict(row,id=3,paid=True,public=True)])
        with patch("build.api",return_value=page):
            result=rank(webhook_rows(ledger),dt.datetime(2026,2,7,tzinfo=dt.timezone.utc),{}, {})
            self.assertEqual(result["month"],["Anonymous","Demo"])
            self.assertEqual(result["all"],result["month"])
            self.assertNotIn("Never",json.dumps(result))
            self.assertEqual([r[2] for r in webhook_rows({})],["Anonymous","Anonymous"])
            row["name"] = "Shown"
            page["receipts"][1]["name"] = "Hidden"
            self.assertEqual([r[2] for r in webhook_rows({})],["Shown","Anonymous"])
            self.assertEqual([r[2] for r in webhook_rows(ledger)],["Demo","Anonymous"])
        with patch("build.api",return_value=dict(schema=1,receipts=[row,row])):
            with self.assertRaises(ValueError):list(webhook_rows({}))

    def paid(self, rows, now="2026-06-20", ledger={}):
        """The dates a subscription's rows count as paid."""
        day = lambda d: int(dt.datetime.fromisoformat(d+"T12:00:00+00:00").timestamp())
        base = dict(id="membership:1",until=None,amount="5",currency="USD",months=1,anonymous=0,name="Mia",supporter=7)
        rows = [dict(base,row=i,**dict(r,start=day(r["start"]),**({"until":day(r["until"])} if "until" in r else {})))
                for i,r in enumerate(rows,1)]
        with patch("build.api",return_value=dict(schema=1,members=rows)):
            events = list(member_rows(ledger,dt.datetime.fromisoformat(now+"T13:00:00+00:00")))
        return [e[3][:10] for e in events], events

    def test_members(self):
        # No renewal is told of: each month up to now is paid.
        self.assertEqual(self.paid([dict(start="2026-01-31")],"2026-04-29")[0],["2026-01-31","2026-02-28","2026-03-31"])
        self.assertEqual(self.paid([dict(start="2025-06-20",months=12)])[0],["2025-06-20","2026-06-20"])
        # Renewals that are told of are not counted twice, however late the event's period begins.
        self.assertEqual(self.paid([dict(start="2026-04-10"),dict(start="2026-05-11"),dict(start="2026-05-12")],"2026-06-01")[0],
                         ["2026-04-10","2026-05-12"])
        # Ended with its period, ended at once, and paused, then resumed.
        self.assertEqual(self.paid([dict(start="2026-03-10",until="2026-04-10")])[0],["2026-03-10"])
        self.assertEqual(self.paid([dict(start="2026-03-10",until="2026-03-10")])[0],[])
        self.assertEqual(self.paid([dict(start="2026-02-10",until="2026-03-15"),dict(start="2026-06-01")])[0],
                         ["2026-02-10","2026-03-10","2026-06-01"])
        self.assertEqual(self.paid([dict(start="2026-03-10")],ledger={"excludeCoffee":["membership:1"]})[0],[])

    def test_everything_one_gave_is_one_total(self):
        now = dt.datetime(2026,6,20,tzinfo=dt.timezone.utc)
        coffee = lambda i,amount,name,supporter=None: dict(id=i,stamp=1781000000,amount=amount,currency="USD",refunded=0,
                                                           anonymous=int(not name),name=name,supporter=supporter)
        page = dict(schema=1,receipts=[coffee(1,"12","Leo"),coffee(2,"4",None,9),coffee(3,"4",None,9),coffee(4,"6","Mia")])
        with patch("build.api",return_value=page):
            events = list(webhook_rows({}))
        # Mia: a coffee of 6 and two months of 5. The one without a name: two of 4, on one row.
        events += self.paid([dict(start="2026-05-10")],"2026-06-19")[1]
        result = rank(events,now,{}, {})
        self.assertEqual(result["all"],["Mia","Leo","Anonymous"])
        self.assertEqual(result["month"],["Leo","Mia","Anonymous"])

    def test_offline(self):
        receipt = dict(public=True, paid=True, date="2026-02-04", usd=3)
        data = [dict(receipt, id="a", name="Demo"), dict(receipt, id="b", name="Someone", date="2026-01-03", usd=5),
                dict(receipt, id="c", name="Hidden", public=False), dict(receipt, id="d", name="Refund", paid=False)]
        result = rank(verified_payments(data), dt.datetime(2026,2,7,tzinfo=dt.timezone.utc), {}, {})
        self.assertEqual(result["month"], ["Demo"])
        self.assertEqual(result["all"], ["Anonymous","Demo"])

    def test_sponsor_account(self):
        viewer = dict(login="barismd", sponsorshipsAsMaintainer={"totalCount":0})
        profile = {"data":{"viewer":viewer}}
        with patch("build.api", return_value=profile) as ask:
            self.assertEqual(list(github()), [])
            ask.assert_called_once()
            self.assertIn("activeOnly:false", ask.call_args.args[2]["query"])
            viewer["sponsorshipsAsMaintainer"]["totalCount"] = None
            with self.assertRaises(ValueError):
                list(github())
            viewer["sponsorshipsAsMaintainer"]["totalCount"] = 0
            viewer["login"] = "other"
            with self.assertRaises(ValueError):
                list(github())
        viewer.update(login="barismd", sponsorshipsAsMaintainer={"totalCount":1})
        page = dict(nodes=[{"id":"a"}], pageInfo=dict(hasNextPage=False))
        with patch("build.api", side_effect=[profile,{"data":{"viewer":{"sponsorshipsAsMaintainer":page}}}]):
            self.assertEqual(list(github()), [{"id":"a"}])

    def test_page(self):
        with patch("build.api",return_value={"errors":["no access"]}):
            with self.assertRaises(ValueError):list(github())
if __name__=="__main__":unittest.main()

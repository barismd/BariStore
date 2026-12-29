"""Produce names only. Never log provider responses, account IDs or amounts."""
import calendar
import datetime as dt
import json
import itertools
import os
import pathlib
import sys
import time
import urllib.request
from decimal import Decimal
from collections import defaultdict


class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Redirect refused")


def api(url, key, body=None):
    headers = {"Authorization": "Bearer " + os.environ[key], "User-Agent": "BariStore-lists",
               "Content-Type": "application/json", "Accept": "application/json"}
    for wait in (0, 2, 5):
        time.sleep(wait)
        try:
            req = urllib.request.Request(url, json.dumps(body).encode() if body else None, headers)
            with urllib.request.build_opener(Direct()).open(req, timeout=20) as response:
                return json.load(response, parse_float=Decimal)
        except OSError:
            if wait == 5:
                raise


def sponsor_query(stage, query, **variables):
    result = api("https://api.github.com/graphql", "SPONSORS_TOKEN",
                 {"query":query,"variables":variables})
    if result.get("errors"):
        # Do not log GraphQL messages, token scopes or response data.
        errors = result["errors"]
        denied = any(isinstance(e, dict) and e.get("type") in ("FORBIDDEN", "INSUFFICIENT_SCOPES")
                     for e in errors)
        print("GitHub Sponsors " + stage + (" permission denied." if denied else " query failed."), flush=True)
        raise ValueError
    return result["data"]["viewer"]


def github():
    # Check all history, including expired and one-time support. A zero count
    # needs no access to tier details or individual sponsor identities.
    owner = sponsor_query("history", """query { viewer { login
        sponsorshipsAsMaintainer(activeOnly:false,first:1) { totalCount } } }""")
    if owner["login"].lower() != "barismd":
        print("GitHub Sponsors account mismatch.", flush=True)
        raise ValueError
    count = owner["sponsorshipsAsMaintainer"]["totalCount"]
    if type(count) is not int or count < 0:
        raise ValueError
    if count == 0:
        return
    cursor = None
    query = """query($after:String){
      viewer{sponsorshipsAsMaintainer(activeOnly:false,first:100,after:$after){
        nodes{id createdAt privacyLevel isActive isOneTimePayment tier{monthlyPriceInCents}
          sponsorEntity{... on User{login} ... on Organization{login}}}
        pageInfo{hasNextPage endCursor}}}}"""
    for _ in range(200):
        block = sponsor_query("payments", query, after=cursor)["sponsorshipsAsMaintainer"]
        yield from block["nodes"]
        if not block["pageInfo"]["hasNextPage"]:
            return
        cursor = block["pageInfo"]["endCursor"]
        if not cursor:
            raise ValueError
    raise ValueError


def instant(stamp):
    return dt.datetime.fromtimestamp(stamp, dt.timezone.utc)


def renewals(start, months, end):
    """When a subscription is paid: at its start, then every `months` months before `end`."""
    yield start
    for n in itertools.count(1):
        years, month = divmod(start.month - 1 + n * months, 12)
        year, month = start.year + years, month + 1
        date = start.replace(year=year, month=month, day=min(start.day, calendar.monthrange(year, month)[1]))
        if date >= end:
            return
        yield date


def pages(path, mark):
    """The Worker's rows, page by page, each with a higher `mark` than the one before."""
    cursor = 0
    for _ in range(500):
        page = api("https://baristore-supporters.barismertdemirci.workers.dev/%s?after=%d" % (path, cursor),
                   "COFFEE_READ_TOKEN")
        batch = page[path]
        if page["schema"] != 1 or not isinstance(batch, list) or len(batch) > 200:
            raise ValueError
        for r in batch:
            if type(r[mark]) is not int or r[mark] <= cursor:
                raise ValueError
            cursor = r[mark]
            yield r
        if len(batch) < 200:
            return
    raise ValueError


def supporter(r, key, ledger):
    """(who, the name shown) for a row. What one anonymous supporter gave is counted together, under no name."""
    name = (ledger.get("coffeeNames", {}).get(key) or r.get("name") or "").strip()
    if r["anonymous"] != 0 or not name or "@" in name or name.casefold() in ("anonymous", "someone", "guest"):
        return "anonymous:" + (("supporter:%d" % r["supporter"]) if r.get("supporter") else key), "Anonymous"
    return "coffee:" + name, name


def member_rows(ledger, now):
    """Memberships and monthly supports: every period paid so far."""
    kept = defaultdict(list)
    for r in pages("members", "row"):
        if r["id"] not in ledger.get("excludeCoffee", []):
            kept[r["id"]].append(r)
    for key, rows in kept.items():
        rows.sort(key=lambda r: r["start"])
        user, name = supporter(rows[-1], key, ledger)
        for r, after in itertools.zip_longest(rows, rows[1:]):
            start, end = instant(r["start"]), now
            # A renewal and the event that tells of it may be some time apart, and one ended within a day was not paid.
            if r["until"]:
                if r["until"] <= r["start"]:
                    continue
                end = min(end, instant(r["until"]) - dt.timedelta(days=1))
            if after:
                if after["start"] - r["start"] < 3 * 86400:
                    continue        # the same period, told of twice
                end = min(end, instant(after["start"]) - dt.timedelta(days=3))
            for date in renewals(start, r["months"], end):
                yield "%s:%s" % (key, date.isoformat()), user, name, date.isoformat(), Decimal(r["amount"]), r["currency"]


def webhook_rows(ledger):
    """An explicit refund always wins over a historical import with the same payment ID."""
    receipts = {}
    for r in ledger.get("coffees", []):
        if r["public"] is True and r["paid"] is True:
            key = int(r["id"])
            if key <= 0 or key in receipts:
                raise ValueError
            receipts[key] = dict(id=key, amount=r["amount"], currency=r["currency"], stamp=r["stamp"],
                                 anonymous=int(r.get("anonymous", True)), refunded=0)
    for r in pages("receipts", "id"):
        if r["refunded"] not in (0, 1):
            raise ValueError
        receipts[r["id"]] = r
    for key, r in receipts.items():
        if r["refunded"] or str(key) in ledger.get("excludeCoffee", []):
            continue
        user, name = supporter(r, str(key), ledger)
        stamp = instant(r["stamp"]).isoformat()
        yield "coffee:"+str(key), user, name, stamp, Decimal(str(r["amount"])), r["currency"]


def sponsor_rows(gh, ledger, now):
    """A monthly sponsor's payments are the months since they began, or those the ledger lists for them."""
    public, recurring = set(), set()
    listed = {p["login"] for p in ledger.get("payments", [])}
    for r in gh:
        if r["privacyLevel"] != "PUBLIC" or not r["sponsorEntity"]:
            continue
        login = r["sponsorEntity"]["login"]
        public.add(login)
        if r["isOneTimePayment"]:
            if not ledger.get("replaceOneTime"):
                yield "gh:"+r["id"], "gh:"+login, login, r["createdAt"], Decimal(r["tier"]["monthlyPriceInCents"])/100, "USD"
        elif login in listed:
            recurring.add(login)
        else:
            start = dt.datetime.fromisoformat(r["createdAt"].replace("Z", "+00:00"))
            for date in renewals(start, 1, now if r["isActive"] else start):
                yield ("gh:%s:%s" % (r["id"], date.isoformat()), "gh:"+login, login, date.isoformat(),
                       Decimal(r["tier"]["monthlyPriceInCents"])/100, "USD")
    for p in ledger.get("payments", []):
        login = p["login"]
        if login in public and p["paid"] is True and (ledger.get("replaceOneTime") or login in recurring):
            yield "payment:"+p["id"], "gh:"+login, login, p["date"], Decimal(str(p["usd"])), "USD"


def rank(events, now, aliases, rates):
    totals, month, names, seen = defaultdict(Decimal), defaultdict(Decimal), {}, set()
    for event, user, name, stamp, amount, currency in events:
        if event in seen:
            continue
        seen.add(event)
        date = dt.datetime.fromisoformat(stamp.replace("Z","+00:00"))
        date = date.astimezone(dt.timezone.utc) if date.tzinfo else date.replace(tzinfo=dt.timezone.utc)
        if date > now:
            continue
        if currency != "USD":
            amount *= Decimal(str(rates[currency]))
        if not amount.is_finite() or amount <= 0:
            raise ValueError
        if not user.startswith("anonymous:") and user in aliases:
            user,name = aliases[user]
        if not name.strip() or len(name)>80 or not name.isprintable() or "@" in name:
            continue
        names[user] = name
        totals[user] += amount
        if (date.year,date.month) == (now.year,now.month):
            month[user] += amount
    def top(d):
        return [names[u] for u in sorted(d,key=lambda u:(-d[u],names[u].casefold(),u))[:10]]
    return {"schema":1,"period":now.strftime("%Y-%m"),"month":top(month),"all":top(totals)}


def verified_payments(payments):
    """Use an owner-reviewed export when provider access is unavailable."""
    if not isinstance(payments, list):
        raise ValueError
    for payment in payments:
        if payment.get("public") is not True or payment.get("paid") is not True:
            continue
        receipt = payment["id"]
        if not isinstance(receipt, str) or not receipt.strip():
            raise ValueError
        name = (payment.get("name") or "").strip()
        if not name or name.casefold() in ("anonymous","someone","guest") or payment.get("anonymous"):
            user, name = "anonymous:" + receipt, "Anonymous"
        else:
            user = "public:" + name
        yield receipt, user, name, payment["date"], Decimal(str(payment["usd"])), "USD"


def build():
    if sys.argv[1:] == ["--offline"]:
        ledger = {}
        events = verified_payments(json.load(sys.stdin, parse_float=Decimal))
    elif not sys.argv[1:]:
        ledger = json.loads(os.environ.get("PAYMENTS_JSON") or "{}")
        now = dt.datetime.now(dt.timezone.utc)
        events = []
        failed = False
        for provider, rows in (("Buy Me a Coffee", itertools.chain(webhook_rows(ledger), member_rows(ledger, now))),
                               ("GitHub Sponsors", sponsor_rows(github(), ledger, now))):
            try:
                events.extend(rows)
                print(provider + " checked.", flush=True)
            except Exception as error:
                status = getattr(error, "code", None)
                reason = "HTTP %d" % status if isinstance(status, int) else type(error).__name__
                print(provider + " unavailable (" + reason + ").", flush=True)
                failed = True
        if failed:
            raise ValueError
    else:
        raise ValueError
    data = rank(events, dt.datetime.now(dt.timezone.utc), ledger.get("aliases",{}), ledger.get("usdRates",{}))
    pathlib.Path("supporters.json").write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    try:
        build()
    except Exception:
        raise SystemExit("No publication. Check provider access, public visibility, currency rates and confirmed payments.") from None

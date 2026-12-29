import worker from "./worker.mjs";
import { DatabaseSync } from "node:sqlite";
import { createHmac,randomBytes } from "node:crypto";
import assert from "node:assert/strict";
const db = new DatabaseSync(":memory:");
const env = { BMC_SIGNING_SECRET:randomBytes(32).toString("hex"), COFFEE_READ_TOKEN:randomBytes(32).toString("hex"),
  DB:{prepare(sql){let q=db.prepare(sql),args=[]; return {bind(...a){args=a;return this},
    run(){return q.run(...args)},all(){return {results:q.all(...args)}}}}}};
const request=(route,args)=>worker.fetch(new Request("https://example.org/"+route,args),env);
const get=()=>request("receipts",{headers:{Authorization:"Bearer "+env.COFFEE_READ_TOKEN}}).then(r=>r.json());
const data={id:1,object:"payment",status:"succeeded",refunded:"false",amount:15,currency:"USD",
  created_at:1719825600,supporter_name:"Sample",supporter_name_type:"default",note_hidden:"false",supporter_email:"private@example.org"};
const send=(extra={},valid=true)=>{
 const body=JSON.stringify({type:"donation.created",live_mode:true,data,...extra});
 const signature=createHmac("sha256",env.BMC_SIGNING_SECRET).update(body).digest("hex");
 return request("webhook",{method:"POST",body:valid?body:body+" ",headers:{"x-signature-sha256":signature}});
};
assert.equal((await request("health")).status,200);
assert.equal((await request("receipts")).status,401);
assert.equal((await send({},false)).status,401);
assert.equal((await send({live_mode:false})).status,200);
await send({type:"wishlist_payment.created"});
assert.deepEqual((await get()).receipts,[]);
await send(); await send();
assert.equal((await get()).receipts.length,1);
assert.equal((await get()).receipts[0].amount,"15");
assert.equal((await get()).receipts[0].name,"Sample");
assert.doesNotMatch(JSON.stringify(await get()),/example.org/);
await send({type:"donation.refunded"}); await send();
assert.equal((await get()).receipts[0].refunded,1);
assert.equal((await get()).receipts[0].name,null);
await send({data:{...data,id:2,supporter_name:"Someone"}});
assert.equal((await get()).receipts[1].anonymous,1);
assert.equal((await get()).receipts[1].name,null);
await send({type:"donation.refunded",data:{...data,id:3}});
await send({data:{...data,id:3}});
assert.equal((await get()).receipts[2].refunded,1);
assert.equal((await send({data:{...data,id:4,amount:-3}})).status,400);
await send({data:{...data,id:5,supporter_name:"@handle"}});
await send({data:{...data,id:6,note_hidden:"true"}});
assert.deepEqual((await get()).receipts.slice(3).map(r=>[r.anonymous,r.name]),[[0,"handle"],[1,null]]);
const members=()=>request("members",{headers:{Authorization:"Bearer "+env.COFFEE_READ_TOKEN}}).then(r=>r.json()).then(r=>r.members);
assert.equal((await request("members")).status,401);
const sub={id:16,object:"membership",duration_type:"month",status:"active",canceled:"false",cancel_at_period_end:"false",paused:"false",
  note_hidden:false,supporter_name:"John",supporter_name_type:"default",supporter_id:2345,supporter_email:"private@example.org",
  amount:5,currency:"USD",canceled_at:null,current_period_start:1767225600,current_period_end:1769904000};
const event=(type,created,extra)=>send({type,created,data:{...sub,...extra}});
assert.equal((await event("membership.started",100)).status,200);
assert.deepEqual(await members(),[{row:1,id:"membership:16",start:1767225600,seen:100,until:null,amount:"5",currency:"USD",months:1,anonymous:0,name:"John",supporter:2345}]);
await event("membership.updated",300,{cancel_at_period_end:"true"});
await event("membership.updated",200);
assert.equal((await members())[0].until,1769904000);
await event("membership.updated",400);
assert.equal((await members())[0].until,null);
await event("membership.paused",500,{status:"paused",paused:"true",paused_at:450});
assert.equal((await members())[0].until,450);
await event("membership.cancelled",600,{status:"canceled",canceled:"true",canceled_at:550});
assert.equal((await members())[0].until,550);
await event("membership.updated",700,{current_period_start:1769904000});
await event("recurring_donation.started",800,{object:"recurring_donation",duration_type:"year",note_hidden:true});
assert.deepEqual((await members()).slice(1).map(r=>[r.id,r.start,r.months,r.name]),[["membership:16",1769904000,1,"John"],["recurring_donation:16",1767225600,12,null]]);
await event("membership.started",900,{id:17,amount:0});
assert.equal((await members()).length,3);
assert.equal((await event("membership.started",900,{current_period_start:null})).status,400);
assert.equal((await event("membership.started",900,{object:"payment"})).status,400);
assert.doesNotMatch(JSON.stringify(await members()),/example.org/);
console.log("Webhook and SQLite tests passed.");

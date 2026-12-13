import test from "node:test";
import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
test("actual probe entry initializes new child ledger without network",()=>{
 const p=spawnSync(process.execPath,["operational/research-probe.mjs","--init-only"],{encoding:"utf8",timeout:10000});
 assert.ifError(p.error);assert.equal(p.status,0,p.stdout+"\n"+p.stderr);
 const lines=p.stdout.split("\n").filter(x=>x.startsWith("SIEVE_PROBE_INIT_ONLY "));
 assert.equal(lines.length,1);
 const out=JSON.parse(lines[0].slice("SIEVE_PROBE_INIT_ONLY ".length));
 assert.deepEqual(out,{events:1,charged:0,request_starts:0,scope:"FIXED_PUBLIC_CONNECTIVITY_ONLY"});
 console.log("SIEVE_PROBE_INIT_REGRESSION "+JSON.stringify(out));
});

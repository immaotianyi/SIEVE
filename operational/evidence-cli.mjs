// Read-only capsule verification or private export; no network dispatch.
import {exportCapsule,verifyCapsule} from "./evidence-capsule.mjs";
const a=process.argv.slice(2);
let result;
if(a[0]==="export"&&a.length===4)result=await exportCapsule(a[1],a[2],a[3]);
else if(a[0]==="verify"&&a.length===4)result=await verifyCapsule(a[1],a[2],a[3]);
else throw Error("usage: evidence-cli.mjs export LEDGER HEAD PRIVATE_FILE | verify PRIVATE_FILE SHA256 LEDGER_HEAD");
console.log(JSON.stringify(result));

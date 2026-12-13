// Offline CLI test fixture only, explicitly loaded by node --import.
// Never used by the normal CLI or native production transport.
globalThis.fetch=async(url)=>{
 const s=String(url);
 if(!s.startsWith("https://api.github.com/search/code?q="))throw Error("offline fixture forbids all other URLs");
 process.stderr.write("SIEVE_TEST_FETCH_INTERCEPTED\n");
 return new Response(JSON.stringify({items:[],total_count:0,incomplete_results:false}),{status:200,headers:{"Content-Type":"application/json"}});
};

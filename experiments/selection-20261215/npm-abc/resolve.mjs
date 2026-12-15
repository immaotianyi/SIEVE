import {fileURLToPath} from 'node:url';
import {relative,resolve} from 'node:path';
import {statSync} from 'node:fs';
const name=process.argv[2], root=resolve('node_modules',name);
try {
  const path=fileURLToPath(import.meta.resolve(name));
  const local=relative(root,path);
  const ok= !local.startsWith('..') && /\.(?:mjs|js|cjs)$/.test(local) && statSync(path).isFile();
  console.log(JSON.stringify({path:local,ok}));
} catch(e) {console.log(JSON.stringify({ok:false,code:e.code||'ERR'}))}

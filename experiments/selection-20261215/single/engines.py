from base import *
import re,sqlite3,io,csv,datetime,tempfile,shutil,html.parser,functools
from urllib.parse import urljoin
import html as htmllib
import pandas as pd,numpy as np
from lxml import html as lhtml,etree
from bs4 import BeautifulSoup
from packaging.version import Version
import pydantic_core as pc
from dateutil import parser as dates
import httpx,requests,json5,wcwidth
from fnmatch import fnmatchcase
import glob,unicodedata
NO={'reject':True}
EX={'engine_error':True}
# All executables, arguments and templates below belong to this fixed benchmark.
# No model-produced commands, arbitrary input, network URLs fetched or candidate installation.
NPM=Path(shutil.which('node')).resolve().parents[1]/'lib/node_modules/npm/node_modules'
if not (NPM/'semver').exists():NPM=Path(subprocess.check_output(['npm','root','-g'],text=True).strip())/'npm/node_modules'
def cmd(args,x='',cwd=None,codes=(0,)):
 env={k:v for k,v in os.environ.items() if k in ('PATH','TMPDIR','SYSTEMROOT')}
 env.update(LC_ALL='en_US.UTF-8',LANG='en_US.UTF-8',TZ='UTC',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null',HOME=str(H/'empty'))
 proc=subprocess.run(args,input=x.encode(),capture_output=True,cwd=cwd,env=env,timeout=5)
 if proc.returncode not in codes:raise RuntimeError((Path(args[0]).name,proc.returncode,proc.stderr.decode('utf8','replace')[:110]))
 return proc.stdout.decode()
def node(s,x):
 return json.loads(cmd(['node','-e',"const x=JSON.parse(require('fs').readFileSync(0,'utf8')), deps=process.argv[1]; console.log(JSON.stringify((()=>{"+s+"})()))",str(NPM)],dump(x)))
def rb(s,x):
 return json.loads(cmd(['ruby','-rjson','-e','x=JSON.parse(STDIN.read); v=begin; '+s+'; end; puts JSON.generate(v)'],dump(x)))
def pl(s,x):
 return json.loads(cmd(['perl','-MJSON::PP','-e','use utf8; my $x=decode_json(do{local $/;<STDIN>});'+s+'; print encode_json($v);'],dump(x)))
def sql(stmt,args): 
 with sqlite3.connect(':memory:') as db:return db.execute(stmt,args).fetchone()[0]
def csvread(i,x):
 x=x.removeprefix('\ufeff')
 if i in 'ae':
  return pd.read_csv(io.StringIO(x,newline=''),header=None,engine='c' if i=='a' else 'python',dtype=str,na_filter=False).values.tolist()
 if i=='b':return np.loadtxt(io.StringIO(x,newline=''),dtype=str,delimiter=',',comments=None,ndmin=2,quotechar='"').tolist()
 if i=='c':return rb("require 'csv'; CSV.parse(x).map{|row|row.map{|f|f.to_s}}",x)
 if i=='d':
  with tempfile.TemporaryDirectory() as d:
   (Path(d)/'in.csv').write_bytes(x.encode())
   n=x.splitlines()[0].count(',')+1
   cols=','.join('col'+str(j)+' TEXT' for j in range(n))
   res=cmd(['sqlite3','-batch','-init','/dev/null',':memory:'],f'CREATE TABLE r({cols});\n.mode csv\n.import in.csv r\n.mode json\nSELECT * FROM r;\n',cwd=d)
   return [list(v.values()) for v in json.loads(res)]
 if i=='f':return list(csv.reader(io.StringIO(x,newline='')))
 if i=='g':return pl(r'use Text::ParseWords;my $v=[map {my @t=parse_line(",",0,$_); [map {defined $_ ? "$_" : ""} @t]} split /\r?\n/,$x]',x)
 return np.genfromtxt(io.StringIO(x,newline=''),dtype=str,delimiter=',',comments=None,ndmin=2,autostrip=False).tolist()
def relay(i,x):
 try:
  if i=='a':return node("try{return JSON.parse(x)}catch(e){return {reject:true}}",x)
  if i=='b':return rb('begin;JSON.parse(x);rescue JSON::ParserError;{"reject"=>true};end',x)
  if i=='c':return json.loads(json.dumps(json.loads(x),allow_nan=False))
  if i=='d':return json.loads(sql('SELECT json(?)',[x])) if sql('SELECT json_valid(?)',[x]) else NO
  if i=='e':
   p=subprocess.run(['jq','-c','.'],input=x.encode(),capture_output=True,timeout=4)
   if p.returncode==5:return NO
   if p.returncode:raise RuntimeError('jq error')
   return json.loads(p.stdout)
  if i=='f':return json.loads(pc.to_json(pc.from_json(x)))
  if i=='g':return json.loads(json.dumps(json5.loads(x),allow_nan=False))
  return pl(r'my $v=eval{JSON::PP->new->decode($x)}; if($@){$v={reject=>JSON::PP::true}}',x)
 except (ValueError,OverflowError):return NO
def links(i,x):
 base,rel=x
 if i=='a':return urljoin(base,rel)
 if i=='b':return node("return new URL(x[1],x[0]).href",x)
 if i=='c':return rb("require 'uri';URI.join(x[0],x[1]).to_s",x)
 if i=='d':return str(httpx.URL(base).join(rel))
 if i=='e':return pl('use URI; my $v=URI->new_abs($x->[1],$x->[0])->as_string',x)
 if i=='f':return requests.Request('GET',urljoin(base,rel)).prepare().url
 if i=='g':return node("return require('url').resolve(x[0],x[1])",x)
 tree=lhtml.fromstring('<a href="'+htmllib.escape(rel)+'">x</a>');tree.make_links_absolute(base);return tree.get('href')
class Anchors(html.parser.HTMLParser):
 def __init__(self):
  super().__init__();self.anchors=[];self.active=False
 def handle_starttag(self,tag,attrs):
  if tag=='a':self.active=True;self.anchors.append('')
 def handle_endtag(self,tag):
  if tag=='a':self.active=False
 def handle_data(self,x):
  if self.active:self.anchors[-1]+=x
def parsehtml(i,x):
 if i in 'ac':return [a.get_text() for a in BeautifulSoup(x,'html.parser' if i=='a' else 'lxml').find_all('a')]
 if i=='b':return [a.text_content() for a in lhtml.fragment_fromstring(x,create_parent=True).xpath('.//a')]
 if i=='d':
  p=Anchors();p.feed(x);p.close();return p.anchors
 if i=='e':return pl("use HTML::TreeBuilder;my $t=HTML::TreeBuilder->new; $t->parse_content($x);my $v=[map {$_->as_text} $t->look_down(_tag=>'a')]",x)
 if i=='f':return rb("""require 'rexml/document'; doc=REXML::Document.new('<r>'+x+'</r>'); REXML::XPath.match(doc,'//a').map{|a|REXML::XPath.match(a,'.//text()').map{|item|item.value}.join}""",x)
 if i=='g':
  import xml.etree.ElementTree as et
  return [''.join(a.itertext()) for a in et.fromstring('<r>'+x+'</r>').iter('a')]
 return [a.xpath('string(.)') for a in etree.fromstring(x,parser=etree.HTMLParser()).xpath('//a')]
def versions(i,x):
 if i=='a':return sorted(x,key=Version)
 if i=='b':
  with tempfile.TemporaryDirectory() as d:
   cmd(['git','init','-q'],cwd=d)
   oid=cmd(['git','hash-object','-w','--stdin'],'x',d).strip()
   cmd(['git','update-ref','--stdin'],''.join('create refs/tags/'+v+' '+oid+'\n' for v in x),d)
   return cmd(['git','for-each-ref','--sort=version:refname','--format=%(refname:strip=2)','refs/tags'],cwd=d).splitlines()
 if i=='c':return rb("require 'rubygems';x.sort_by{|v|Gem::Version.new(v)}",x)
 if i=='d':return node("return x.sort(new Intl.Collator('en',{numeric:true}).compare)",x)
 if i=='e':return cmd(['env','LC_ALL=C','sort','-V'],'\n'.join(x)+'\n').splitlines()
 if i=='f':return node("return x.sort(require(deps+'/semver').compare)",x)
 if i=='g':return json.loads(sql('select json_group_array(value) from (select value from json_each(?) order by value COLLATE BINARY)',[dump(x)]))
 return sorted(x,key=lambda s:[int(t) if t.isdigit() else t for t in re.split('([0-9]+)',s)])
def paths(i,x):
 pat,files=x
 if i=='a':return sorted(f for f in files if fnmatchcase(f,pat))
 if i=='b':return sorted(node("return x[1].filter(f=>require('path').matchesGlob(f,x[0]))",x))
 if i=='d':return sorted(rb("x[1].select{|f|File.fnmatch(x[0],f,File::FNM_PATHNAME|File::FNM_DOTMATCH)}",x))
 if i=='e':return sorted(f for f in files if Path(f).full_match(pat))
 if i=='g':return sorted(node("return x[1].filter(f=>require(deps+'/minimatch').minimatch(f,x[0],{dot:true}))",x))
 with tempfile.TemporaryDirectory() as d:
  for f in files:
   p=Path(d)/f;assert Path(d).resolve() in p.resolve().parents;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
  if i=='c':
   cmd(['git','init','-q'],cwd=d);cmd(['git','add','-f','.'],cwd=d)
   return sorted(cmd(['git','ls-files','--',':(glob)'+pat],cwd=d).splitlines())
  if i=='f':return sorted(cmd(['rg','--files','--hidden','--no-ignore','-g','/'+pat],cwd=d,codes=(0,1)).splitlines())
  return sorted(glob.glob(pat,root_dir=d,include_hidden=True,recursive=True))
def times(i,x):
 try:
  if i=='c':return node("let t=Date.parse(x);return isNaN(t)?{reject:true}:t*1000",x)
  if i=='d':return rb("require 'time';begin;(Time.iso8601(x).to_r*1000000).to_i;rescue ArgumentError;{'reject'=>true};end",x)
  if i=='f':
   r=sql("SELECT unixepoch(?,'subsec')",[x]);return NO if r==None else round(1000000*r)
  z={'a':datetime.datetime.fromisoformat,'b':dates.isoparse,'e':pd.Timestamp,'g':lambda s:pc.SchemaValidator(pc.core_schema.datetime_schema(tz_constraint='aware')).validate_python(s),'h':dates.parse}[i](x)
  if z.tzinfo is None:return NO
  delta=z-datetime.datetime(1970,1,1,tzinfo=datetime.timezone.utc)
  return (delta.days*86400+delta.seconds)*1000000+delta.microseconds
 except (OverflowError,ValueError):return NO
def split(i,x):
 if i=='a':return node("return Array.from(new Intl.Segmenter('en',{granularity:'grapheme'}).segment(x),p=>p.segment)",x)
 if i=='b':return pl(r'my $v=[$x=~/\X/g]',x)
 if i=='c':return rb('x.grapheme_clusters',x)
 if i=='d':return list(wcwidth.iter_graphemes(x))
 if i=='e':
  a=[]
  for ch in x:
   if a and unicodedata.combining(ch):a[-1]+=ch
   else:a.append(ch)
  return a
 if i=='f':return [sql('SELECT substr(?,?,1)',[x,n+1]) for n in range(len(x))]
 if i=='g':return node('return Array.from(x)',x)
 return json.loads(cmd(['jq','-c','explode | map([.] | implode)'],dump(x)))
APIS=dict(CSV=csvread,JSON=relay,URL=links,HTML=parsehtml,VERSION=versions,GLOB=paths,TIME=times,TEXT=split)
def probe(k,i,case):
 x,y=case
 try:
  z=APIS[k](i,x)
  return dict(ok=json.dumps(z,sort_keys=True)==json.dumps(y,sort_keys=True),actual=z)
 except Exception as exc:
  return dict(ok=False,actual=EX,exception=type(exc).__name__,detail=str(exc).split('\n')[0][:145].replace(str(H),'<local>'))

import { readFile, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
const raw=await readFile(new URL('../../docs/OPPORTUNITY_PATHFINDER_SCHEMAS.json',import.meta.url),'utf8')
const schemas=JSON.parse(raw).components.schemas
function type(s) {
  if(s.$ref)return s.$ref.split('/').at(-1)
  if('const' in s)return JSON.stringify(s.const)
  if(s.enum)return s.enum.map(JSON.stringify).join(' | ')
  if(s.anyOf||s.oneOf)return (s.anyOf||s.oneOf).map(type).join(' | ')
  if(s.type==='array')return `Array<${type(s.items)}>`
  if(s.type==='object')return s.properties?object(s):`Record<string, ${typeof s.additionalProperties==='object'?type(s.additionalProperties):'unknown'}>`
  if(s.type==='integer'||s.type==='number')return 'number'
  if(['string','boolean','null'].includes(s.type))return s.type
  if(!s.type&&Object.keys(s).every(k=>['title','description'].includes(k)))return 'unknown'
  throw new Error(`Unsupported schema ${JSON.stringify(s)}`)
}
function object(s) { const required=new Set(s.required||[]);return `{\n${Object.entries(s.properties).map(([k,v])=>`  ${k}${required.has(k)?'':'?'}: ${type(v)}`).join('\n')}\n}` }
const text=`// Generated from actual Phase 7 OpenAPI; identifiers and paise remain strings.\n// Source SHA-256: ${createHash('sha256').update(raw).digest('hex')}\n\n`+Object.entries(schemas).map(([k,v])=>`export ${v.type==='object'&&v.properties?'interface':'type'} ${k}${v.type==='object'&&v.properties?' ':' = '}${type(v)}`).join('\n\n')+'\n'
const target=new URL('../src/api/pathfinderTypes.ts',import.meta.url)
if(process.argv.includes('--check')) {if(await readFile(target,'utf8')!==text)throw new Error('Pathfinder contract differs; regenerate types')} else await writeFile(target,text)

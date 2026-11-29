// Generate the complete Phase 3A response contract without adding dependencies.
import { readFile, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'

const source = new URL('../../docs/TRAJECTORY_INTELLIGENCE_SCHEMAS.json', import.meta.url)
const target = new URL('../src/api/trajectoryTypes.ts', import.meta.url)
const raw = await readFile(source, 'utf8')
const schemas = JSON.parse(raw).components.schemas

function type(schema) {
  if (schema.$ref) return schema.$ref.split('/').at(-1)
  if ('const' in schema) return JSON.stringify(schema.const)
  if (schema.enum) return schema.enum.map((value) => JSON.stringify(value)).join(' | ')
  if (schema.anyOf || schema.oneOf) return (schema.anyOf || schema.oneOf).map(type).join(' | ')
  if (schema.allOf) return schema.allOf.map(type).join(' & ')
  if (schema.type === 'array') return `Array<${type(schema.items)}>`
  if (schema.type === 'object') {
    if (schema.properties) return object(schema)
    return `Record<string, ${typeof schema.additionalProperties === 'object' ? type(schema.additionalProperties) : 'unknown'}>`
  }
  if (schema.type === 'integer' || schema.type === 'number') return 'number'
  if (['string', 'boolean', 'null'].includes(schema.type)) return schema.type
  if (Object.keys(schema).length === 0) return 'unknown' // Actual JsonValue schema.
  throw new Error(`Unsupported response schema: ${JSON.stringify(schema)}`)
}

function object(schema) {
  const required = new Set(schema.required || [])
  return `{
${Object.entries(schema.properties).map(([name, value]) => `  ${name}${required.has(name) ? '' : '?'}: ${type(value)}`).join('\n')}
}`
}

const declarations = Object.entries(schemas).map(([name, schema]) =>
  schema.type === 'object' && schema.properties
    ? `export interface ${name} ${object(schema)}`
    : `export type ${name} = ${type(schema)}`,
)
declarations.push("export type TrajectoryEventKind = TimelineItem['event_kind']")
declarations.push("export type EvaluationState = OpportunityEvolutionItem['evaluation_state']")
declarations.push(`export const trajectoryEventKinds: ReadonlyArray<TrajectoryEventKind> = ${JSON.stringify(schemas.TimelineItem.properties.event_kind.enum, null, 2)}`)
declarations.push(`export const evaluationStates: ReadonlyArray<EvaluationState> = ${JSON.stringify(schemas.OpportunityEvolutionItem.properties.evaluation_state.enum, null, 2)}`)
const content = `// Generated from all ${Object.keys(schemas).length} reachable Phase 3A schemas. Do not edit by hand.
// Source SHA-256: ${createHash('sha256').update(raw).digest('hex')}
// JSON dates and domain IDs remain strings; optional/default and nullable fields are distinct.
\n${declarations.join('\n\n')}\n`
if (process.argv.includes('--check')) {
  if (await readFile(target, 'utf8') !== content) throw new Error('Trajectory types differ from the actual schema bundle; regenerate them.')
  console.log(`Verified ${Object.keys(schemas).length} trajectory schemas.`)
} else {
  await writeFile(target, content)
  console.log(`Generated ${Object.keys(schemas).length} trajectory schemas.`)
}

export const meta = {
  name: 'codexchild-v031-r4-provider-smoke',
  description: 'Bounded read-only provider transport smoke after R4 settlement repair',
  phases: ['Smoke'],
}

const schema = {
  type: 'object',
  required: ['marker', 'pass'],
  properties: {
    marker: { type: 'string', enum: ['CODEXCHILD_V031_R4_PROVIDER_SMOKE_OK'] },
    pass: { type: 'boolean', enum: [true] },
  },
}

const value = await agent(args.prompt, {
  name: 'smoke',
  task: 'Read-only provider smoke',
  role: 'mechanical',
  phase: 'Smoke',
  schema,
})
return { value }

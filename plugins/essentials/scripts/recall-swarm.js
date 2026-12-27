export const meta = {
  name: 'recall-swarm',
  description: 'Readers go through past sessions, at most ten at a time, until the answer is ready',
  phases: [{ title: 'Find' }, { title: 'Read' }, { title: 'Answer' }, { title: 'Script' }],
}

// recall-read.py replaces the next line and saves the copy in the run folder.
const RUN = {}
const AT_ONCE = 10
const MOST_STEPS = 60
const SORTING = ['group', 'join'] // they return numbers and titles, no judgement of the text
const STEP = {
  type: 'object',
  properties: { do: { type: 'string', enum: ['read', 'hand back'] }, stage: { type: 'string' }, tasks: { type: 'array', items: { type: 'string' } } },
  required: ['do', 'stage', 'tasks'],
}

async function read({ stage, tasks }) {
  const queue = tasks.slice()
  const reader = async () => {
    while (queue.length) {
      const task = queue.shift()
      const [batch, attempt] = task.split('.')
      await agent(
        `RECALL-ASSIGNMENT ${RUN.id}/${batch}/${attempt}\nRead ${RUN.folder}/batches/${task}/task.md and do that task.`,
        { label: `${stage} ${batch}`, phase: RUN.phases[stage], schema: RUN.schemas[stage], agentType: 'essentials:recall-reader', ...(SORTING.includes(stage) ? { effort: 'low' } : {}) },
      ).catch(() => null)
    }
  }
  await parallel(Array.from({ length: Math.min(AT_ONCE, tasks.length) }, () => reader))
}

// The script checks the readers and names the next ones. The agent that calls it sees batch names, never text.
async function following(number) {
  const step = await agent(`Run this command:\n${RUN.command} --number ${RUN.swarm}.${number}`, {
    label: `script ${number}`,
    phase: 'Script',
    schema: STEP,
    effort: 'low',
    agentType: 'essentials:recall-coordinator',
  }).catch(() => null)
  return step || { do: 'hand back' }
}

let step = RUN.first
for (let number = 1; step.do === 'read' && number <= MOST_STEPS; number += 1) {
  await read(step)
  step = RUN.steps ? await following(number) : { do: 'hand back' }
}
return 'Readers ended.'

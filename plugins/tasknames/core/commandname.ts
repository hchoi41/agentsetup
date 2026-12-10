// Which slash-command name this mod may take without replacing another command.

export type CommandName = 'task' | 'tn'

export type ListedCommand = { name: string; source?: string; plugin?: string }

/**
 * The names this mod may register, in order of preference: `task`, then `tn`,
 * less every name another command already holds (compared without case). A
 * command this plugin registered itself (an earlier session start) does not
 * block its own name.
 */
export const freeCommandNames = (listed: readonly ListedCommand[], ownPlugin: string): CommandName[] => {
  const taken = new Set<string>()
  for (const c of listed) {
    if (c.source === 'plugin' && c.plugin === ownPlugin) continue
    taken.add(c.name.toLowerCase())
  }
  return (['task', 'tn'] as const).filter(n => !taken.has(n))
}

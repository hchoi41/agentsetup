# Anthropic Skill Best Practices — Key Takeaways

Source: "The Complete Guide to Building Skills for Claude" (Anthropic, Jan 2026)

## Critical Rules We Must Follow

1. **SKILL.md naming** — Must be exactly `SKILL.md` (case-sensitive)
2. **Folder naming** — kebab-case only
3. **No README.md inside skill folder** — All docs in SKILL.md or references/
4. **YAML frontmatter** — Must have `---` delimiters, `name` and `description` required
5. **No XML tags** (`<` or `>`) in frontmatter — security restriction
6. **Description must include what and when** — trigger phrases are critical
7. **SKILL.md under 5,000 words** — move detailed docs to references/
8. **No "claude" or "anthropic" in skill name** — reserved

## Progressive Disclosure (3 levels)
- **Level 1 (YAML frontmatter)**: Always in system prompt. Minimal — just enough to trigger.
- **Level 2 (SKILL.md body)**: Loaded when skill is relevant. Full instructions.
- **Level 3 (references/)**: Linked files loaded only as needed.


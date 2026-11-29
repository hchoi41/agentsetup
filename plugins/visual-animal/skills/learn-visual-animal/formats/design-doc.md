# Design doc (RFC · ADR)

What the reader wants to know: what is the problem · what was decided · why not the other options

| Depth | Section | What to fill |
|---|---|---|
| brief | One-line summary | What. The verb is the status: `proposed` · `decided` · `dropped` |
| | Problem | One scene of what is happening now |
| | Big picture | Diagram: the flow after the decision |
| | Chosen and rejected options | The chosen one and the rejected ones, up to five. One line of reason per option |
| | Trade-offs | One per option. Do not list only the good |
| detailed | Goals and non-goals | Goals, and what could have been done but was left out |
| | Alternatives compared | Table measuring the options above by the same criteria. Only columns the doc states. Remaining options go here too |
| | Behavior by situation | Table: when this · then this |
| | Open questions | Open questions and who decides them |
| in-depth | Detailed design | Data, API, sequence, by real names |
| | Cross-cutting concerns | Security, privacy, operations, cost |
| | Rollout and rollback | Rollout order and how to roll back |

- Diagram: if the current flow and the decided flow differ, color only the changed lines.
- Mistakes: do not fill sections the doc does not cover with guesses. A blank stays blank.
- Structure borrowed from: [Design Docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/) (alternatives are one of the most important sections), [ADR](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions) (status and consequences, bad ones included)

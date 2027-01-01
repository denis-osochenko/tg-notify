# Project instructions

## Git worktrees

- Create every git worktree under `.worktrees/` in this repo (already git-ignored): `git worktree add .worktrees/<task> -b <branch> <base>`.
- Never create worktrees under `.claude/worktrees/` or outside the repo.
- For subagents, create the worktree yourself in `.worktrees/<task>` and dispatch the Agent without `isolation: "worktree"` (that option writes to `.claude/worktrees/`). Tell the subagent to work only in that path.
- Remove the worktree and its branch after merging: `git worktree remove .worktrees/<task> && git branch -D <branch>`.

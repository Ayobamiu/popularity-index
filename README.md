# Popularity Index

A "Forbes list for popularity": ranking people by attention across every platform, with daily and monthly trends. It is designed to be simple, scalable to any platform, and arbitrage-free.

- **[SPEC.md](SPEC.md)**: goal, criteria, contract, validation, roles. Start here.
- **`tests/acceptance/`** plus **`popindex/types.py`**: the frozen contract (git tag `contract-v1`). Done means these pass. Only the owner changes them, by re-tagging.
- **`cortex.goal.json`**: the goal for the [cortex](../cortex) orchestrator, which builds this unattended.

```sh
uv run pytest tests/acceptance -q        # how close v1 is
node ../cortex/bin/cortex.mjs run .      # let the agents work on it
node ../cortex/bin/cortex.mjs status     # check in
```

Agents work on the branch `cortex/popularity-index/main`. `main` only changes when you merge.

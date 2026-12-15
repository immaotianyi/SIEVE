# R44 • Why two known answers disappeared

On the exact [R42](../r42-module-transfer/README.md) heapq.py file, R38 found the declaration on lines 316–394. R39 rejected it. The sole wildcard import on line 583 was sufficient to reproduce both abstentions. Replacing only that import with a no-op on a copy of the syntax tree recovered YES for reverse and NO for sorted, at the same definition. A separate shadow, rebinding or decorator still caused abstention in all six synthetic probes.

This localizes the cause to the binding rule. A wildcard can replace a function, so unconditional deletion or fallback to the old parser is unsound. R45 instead tests whether a bounded, isolated observation of the dependency's exports can exclude a collision. The edited tree is never evidence of runtime behavior. This is a diagnosis on public cases.

[Protocol](contract.json) frozen at `e0a954b3a7c3cc788b95fee0f8435e59d1f5c42f` · [Results](results.json) · 4/4 logical operations, zero new calls to the studied API. Reproduce with Linux CPython 3.12.16 from the repository root.

```sh
python3 -I -S -B experiments/r44-binding/diagnose.py
```

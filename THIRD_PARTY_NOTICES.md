# Third-party notices

## pstack

Source: https://github.com/cursor/plugins/tree/main/pstack at commit
6e5454d3122958dd6a90e7299668a37cf2440ec3. This package is an unofficial port. It is
not made or endorsed by Lauren Tan or Cursor.

Ported and adapted for OpenCode:

- `.opencode/skills/pstack-principles/`: the 24 `principle-*` skills, regenerated
  by `tools/port_pstack.py` (frontmatter turned into a When line, links mapped to
  this package), plus an index taken from the Principles section of `poteto-mode`.
- `.opencode/skills/pstack-swarm/`, `pstack-arena/`, `pstack-interrogate/`: the
  `swarm`, `arena` and `interrogate` skills, adapted to run local OpenCode
  subagents on the user's configured models, with an Evidence section added.

License of the original work:

```text
MIT License

Copyright (c) 2026 Lauren Tan

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---
type: Agent Rulebook
---
# Work size

This page is the size class of a unit of work: a feature, a fix, a refactor or any other item. Size is the shape of the change, never the time it takes. It decides whether a design note is written, and whether one fresh subagent or separate ones test and review the change (`definition-of-done.md`).

| Size | The change |
| --- | --- |
| **S** | Stays inside one module. No interface, data shape or stored format changes, no new dependency, and no write path, secret path or module boundary is touched. |
| **M** | Changes an interface, a data shape or a stored format, or touches more than one module, inside the existing design. |
| **L** | Adds a module, a dependency or a surface, or changes the design. |

An item that touches a write path, a secret path or a module boundary is M at least, whatever else it changes. In doubt, take the larger size. A size is written as `S`, `M` or `L` next to the item it classes, in its board item, its brief or its design note.

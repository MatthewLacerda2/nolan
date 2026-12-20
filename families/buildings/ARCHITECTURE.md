## Scope clarification: Fundamentals first

Treat procedural building generation as an established field. Do not attempt to research or implement advanced procedural architecture techniques unless a concrete requirement makes them necessary.

The objective is not to create an academically sophisticated architecture generator. It is to create a practical tool that generates believable, reusable exterior buildings for games.

Use straightforward, proven techniques:
- Parametric dimensions.
- Modular geometry.
- Repeating floor and facade patterns.
- Grid-based window placement.
- Reusable architectural components.
- Seeded random variation.
- Simple archetype-specific rules.

Prefer simple solutions over sophisticated abstractions.

### What matters most

1. Building proportions and silhouettes.
2. Configurable width, depth, and floor count.
3. Believable facade layouts.
4. Reusable windows, doors, storefronts, and other basic components.
5. A few recognizable NYC architectural styles.
6. Reliable GLB export.
7. Headless preview rendering.
8. Deterministic output.

### What can be skipped

Do not implement:
- Advanced grammar-based architecture systems.
- Complex constraint solvers.
- Structural engineering simulation.
- Physically accurate construction systems.
- Sophisticated urban planning algorithms.
- Advanced LOD generation.
- Destruction systems.
- Complex material or texture generation.
- An elaborate plugin architecture.
- Features intended for architectural visualization rather than game assets.

If a feature is not necessary to generate a convincing exterior building, leave it out.

### Implementation philosophy

Use Blender's existing capabilities instead of recreating functionality that Blender already provides.

Keep the code understandable and easy for another AI agent to modify. Avoid premature abstraction and unnecessary dependencies.

Start with a working implementation as quickly as possible. Generate preview renders, inspect them, and improve the actual visual results.

The generator should be deterministic and extensible, but it does not need to be an elaborate software framework.

**A handful of good building archetypes that work reliably is the goal. Not a universal architectural system.**

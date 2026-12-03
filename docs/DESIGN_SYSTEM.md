# BRUTALinux Design System

## Core Principles

1. **Yellow + Black Core**: Signature Signal Yellow (`#FFE600`) paired with Pitch Black (`#000000` / `#0A0A0A`) and warm Paper White (`#FFFDF5`).
2. **Hard Edges & Thick Borders**: `2px`–`3px` solid borders (`0px`–`4px` max radius) with zero-blur offset shadows (`2px`/`4px`/`6px`).
3. **High Contrast in Both Modes**:
   - **Light**: Paper canvas (`#FFFDF5`), white surfaces (`#FFFFFF`), black ink (`#0A0A0A`), black borders & hard black shadows.
   - **Dark**: Ink black canvas (`#0A0A0A`), charcoal surfaces (`#141414`), paper text (`#FFFDF5`), yellow borders & hard yellow shadows.
4. **Lightweight First**: No heavy build toolchains; CSS variables, GTK `@define-color` sheets, and standard-library Python verification only.

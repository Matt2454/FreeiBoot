# Development instructions

- Keep all A4Linux work offline and software-only unless the project owner explicitly changes the scope. Do not access physical hardware, flash firmware, perform NAND operations, activate the legacy Linux handoff, bypass security, or merge upstream changes.
- Preserve the Apple TV 2G Linux handoff as disabled. A build, source audit, emulator run, or mocked test is not evidence that code works on Apple TV 2G hardware.
- Separate source-verified facts, externally documented facts, inference, and unknowns. Record the exact source path, symbol, and Git commit for source claims. Do not fill missing hardware values by guesswork.
- Treat Apple TV 2G/AppleTV2,1 board details as distinct from generic Apple A4/other A4 devices. Reused SoC code or constants do not establish board-level validity.
- Avoid persistent storage writes in bring-up work. NAND/H2FMI/VFL/YAFTL remain outside the initial Linux boot path.
- Make focused changes, follow existing C/build conventions, and add tests for introduced behavior. Prefer existing mocked-storage tests and the reproducible `aTV2G` build for offline validation.
- Do not commit generated binaries, build outputs, logs, temporary files, or credentials. Keep milestone documentation and source provenance with the relevant changes.
- Commit each requested task separately when the task calls for separate commits; do not amend existing commits.

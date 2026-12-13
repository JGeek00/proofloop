---
name: proofloop-ui
description: Checks screens, interactions, design and accessibility through a browser, simulator or emulator. Acts only in the role assigned by proofloop.
---

# UI test

Check the authorized tools and the current project. Inspect the repository navigation guide, for example `docs/emulator-navigation.md`, and the platform-specific instructions. Never assume device IDs, tab indexes, dynamic data or that a configured MCP is responding.

1. Reserve the device or browser with the orchestrator. Identify platform, version, size, language and tested build. Use tools admitted by the environment: the project's UI runner or the browser, iOS or Android MCP. For a browser in T3, respect the thread's tool rules. Use test devices and avoid external effects.
2. Navigate through the real entry point. Rediscover dynamic elements by semantics. Reproduce the exact gesture and check the result, reverse navigation and runtime errors. If the failure depends on incremental typing, gestures, transitions or latency, repeat that sequence. For ports, contrast reference and target with the same data. Test the affected sizes and content states.
3. Compare the requested design points with the reference: hierarchy, crops, spacing, states, gestures and relevant native styles. Choose screenshots, accessibility trees or traces that prove the property. Preserve evidence privacy.
4. Save durable evidence in the task state directory given by `proofloop status`, outside the repository. Use absolute, new paths per attempt. Report what you observed per S# and how to reproduce it. If the MCP fails, try an equivalent authorized path. Without essential evidence, report the block without simulating a result or asking the user to do work available to the agent.

Never modify the implementation or the criteria. Return control to the orchestrator.

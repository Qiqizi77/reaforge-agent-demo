# Procedural Audio Skill

Codex skill for designing, implementing, and reviewing procedural game
audio: synthesized effects, real-time generative systems, granular or
resynthesis tools, physics-driven sound, and hybrid sample-plus-synthesis
workflows.

## Evidence Policy

- Prefer primary or stable sources: official engine/API documentation,
  university-hosted books, academic publishers, and peer-reviewed papers.
- Do not invent DSP claims, acoustic behavior, API names, version details,
  or performance guarantees. If a claim cannot be verified, omit it or mark
  it as unverified.
- For project-specific behavior, inspect the actual source, assets, build
  scripts, and runtime logs before recommending changes.
- For API behavior, check the exact engine, browser, middleware, or plugin
  version used by the project.

## Scope

- In scope: procedural SFX, interactive synthesis, granular processing,
  runtime parameter mapping, audio-thread-safe implementation guidance,
  validation plans, and concise design notes with citations.
- Out of scope unless the user supplies project evidence: exact
  game-specific sound design lore, undocumented vendor behavior, and
  unsupported claims about realism or perceptual quality.

## Verified Source Anchors

Sources checked on 2026-05-07. Use newer versioned documentation when a
project requires it.

- Andy Farnell, "Procedural Audio Theory and Practice", Oxford Handbook of
  Interactive Audio:
  https://academic.oup.com/edited-volume/37182/chapter/324108775
- Andy Farnell, "Designing sound: procedural audio research based on the
  book by Andy Farnell", repository record:
  https://repositorio.ucp.pt/handle/10400.14/13552
- Julius O. Smith, "Physical Audio Signal Processing":
  https://www.dsprelated.com/freebooks/pasp/
- Miller Puckette, "Theory and Techniques of Electronic Music":
  https://msp.ucsd.edu/techniques/v0.04/book-html/
- IRCAM Web Audio Tutorials, "Granular Synthesis":
  https://ircam-ismm.github.io/webaudio-tutorials/scheduling/granular-synthesis.html
- MDN, "AudioWorkletProcessor: process() method":
  https://developer.mozilla.org/en-US/docs/Web/API/AudioWorkletProcessor/process
- Unity Scripting API, `MonoBehaviour.OnAudioFilterRead`:
  https://docs.unity.cn/ScriptReference/MonoBehaviour.OnAudioFilterRead.html
- Unreal Engine API, `USoundWaveProcedural::OnGeneratePCMAudio`:
  https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Sound/USoundWaveProcedural/OnGeneratePCMAudio
- Unreal Engine, "MetaSounds: The Next Generation Sound Sources":
  https://dev.epicgames.com/documentation/en-us/unreal-engine/metasounds-the-next-generation-sound-sources-in-unreal-engine

---
name: procedural-audio
description: Procedural game-audio design and implementation guidance for synthesized SFX, real-time generative systems, granular processing, physics-driven sound, runtime parameter mapping, audio-thread-safe DSP, and validation of generated audio.
---

# Procedural Audio

Use this skill when a task involves generated or synthesized audio for a
game, interactive app, engine plugin, web audio tool, or audio middleware
workflow.

## Evidence Discipline

1. Verify API behavior against official docs for the exact runtime whenever
   possible: Unity, Unreal, Web Audio, middleware SDKs, plugin docs, or the
   local project source.
2. Ground DSP and synthesis concepts in reputable sources such as academic
   books, university materials, or peer-reviewed papers.
3. Do not present unverified acoustic, perceptual, performance, or product
   claims as facts. If reliable evidence is missing, state that the point is
   not verified and leave it out of implementation requirements.
4. Cite sources in design notes, documentation, or user-facing explanations
   whenever the answer depends on external facts.

## Intake Checklist

- Target runtime: engine, language, middleware, plugin format, browser, or
  offline renderer.
- Audio callback model: sample rate, buffer size or render quantum, thread
  constraints, channel format, and ownership of output buffers.
- Sound role: one-shot SFX, loop, ambience bed, interactive instrument,
  vehicle/weapon/footstep model, UI sound, music layer, or analysis tool.
- Control inputs: game events, velocity, collision impulse, material,
  surface type, RPM, wind, distance, health, state, or user automation.
- Design constraints: CPU budget, memory budget, determinism, platform
  targets, latency, asset size, authoring workflow, and debugging needs.
- Reference material: supplied recordings, game footage, spectrograms,
  existing assets, or designer notes. If absent, request or build a clearly
  labeled synthetic prototype instead of claiming realism.

## Method Selection

- Use subtractive/additive/FM/wavetable synthesis when the target is
  controllable, tonal, synthetic, UI-like, or benefits from compact
  parameterization. Use Puckette-style synthesis fundamentals for oscillator,
  envelope, filtering, waveshaping, and delay-line reasoning.
- Use noise, filtered noise, envelopes, random modulation, and layered
  transients for impacts, wind, fire, electricity, machinery, and other
  stochastic or broadband effects.
- Use granular processing when the design starts from recorded material and
  needs time stretching, texture clouds, evolving pads, glitch, or controlled
  variation. IRCAM describes granular synthesis as splitting audio into small
  grains around 5 to 200 ms and layering/manipulating them.
- Use physical modeling, modal synthesis, resonators, delay lines, or digital
  waveguides when game parameters map naturally to physical causes such as
  object size, tension, strike velocity, tube length, or resonant material.
  Use Smith's physical audio signal processing material for waveguide and
  resonator grounding.
- Use a hybrid sample-plus-synthesis design when realism, production time, or
  source identity matters more than full procedural generation.

## Implementation Rules

- Keep audio render callbacks real-time safe: avoid blocking I/O, locks,
  heap allocation in the hot path, logging, network calls, and calls to APIs
  that are not documented as audio-thread safe.
- Treat buffer length as dynamic when the API permits it. MDN notes that Web
  Audio render quanta should be inspected rather than assumed fixed.
- Smooth or ramp runtime parameters that affect gain, pitch, filter cutoff,
  playback rate, delay time, or oscillator frequency to avoid clicks.
- Add gain staging and limiting strategy before summing many procedural
  voices. Do not normalize away a clipping bug without identifying its cause.
- Control aliasing for nonlinear, FM, wavetable, hard-sync, sample-rate
  conversion, and very bright transient designs.
- Make random variation reproducible when tests, gameplay sync, or networked
  determinism require it. Store seeds or derive them from stable events.
- Expose musically or physically meaningful parameters instead of raw DSP
  internals unless the user is building a research or debug tool.

## Validation

- Render short offline examples when the stack supports it, then inspect for
  clipping, DC offset, discontinuities, aliasing, runaway feedback, and
  envelope clicks.
- Test the real runtime path, not only the offline renderer: editor, packaged
  build, target platform, and worst-case voice counts as appropriate.
- Compare against references by ear and, when useful, by waveform,
  spectrogram, loudness, envelope, and CPU profiling.
- Document assumptions, source links, parameter ranges, and any items that
  still need listening review or platform profiling.

## Source Anchors

- Procedural audio theory: Andy Farnell, Oxford Handbook of Interactive
  Audio, and Farnell's repository-hosted research record.
- Physical modeling: Julius O. Smith, "Physical Audio Signal Processing".
- Synthesis fundamentals: Miller Puckette, "Theory and Techniques of
  Electronic Music".
- Granular synthesis: IRCAM Web Audio Tutorials, "Granular Synthesis".
- Runtime APIs: MDN AudioWorklet, Unity `OnAudioFilterRead`, Unreal
  `USoundWaveProcedural::OnGeneratePCMAudio`, and Unreal MetaSounds docs.

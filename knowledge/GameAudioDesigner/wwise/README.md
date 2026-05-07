# Wwise Skill

Codex skill for Audiokinetic Wwise game-audio integration: Events,
SoundBanks, Game Syncs, RTPCs, States, Switches, interactive music,
Spatial Audio, WAAPI-assisted workflows, and runtime debugging.

## Evidence Policy

- Prefer versioned Audiokinetic documentation for Wwise facts. Match the
  project's Wwise version when possible.
- Inspect the local Wwise project, engine integration, generated bank
  folders, source control state, build scripts, and logs before making
  project-specific claims.
- Do not invent Wwise object names, bank layouts, plugin availability,
  platform support, API signatures, or integration behavior.
- Community posts can suggest troubleshooting leads, but they are not
  authoritative unless confirmed by official docs or local evidence.

## Scope

- In scope: integration checklists, code review guidance, SoundBank and
  Event workflow, RTPC/Game Sync mapping, Spatial Audio setup questions,
  WAAPI boundaries, build validation, and debugging plans.
- Out of scope without project evidence: exact bank strategy, final mix
  decisions, undocumented plugin behavior, and claims tied to a Wwise version
  that has not been verified.

## Verified Source Anchors

Sources checked on 2026-05-07. The current public Wwise docs found during
research were versioned 2025.1.4; replace links with the project's installed
version when necessary.

- Wwise 2025.1.4 Help welcome/version page:
  https://www.audiokinetic.com/en/public-library/2025.1.4_9062/
- Wwise SDK, Integration Details - Events:
  https://www.audiokinetic.com/library/edge/?id=soundengine_events.html&source=SDK
- Wwise 2025.1.4 SDK, `AK::SoundEngine::PostEvent`:
  https://www.audiokinetic.com/en/public-library/2025.1.4_9062/?id=namespace_a_k_1_1_sound_engine_a41e9ef8d42951871fe4a8ae58a29a68e.html&source=SDK
- Wwise 2025.1.4 SDK, Banks general information:
  https://www.audiokinetic.com/en/public-library/2025.1.4_9062/?id=soundengine_banks_general.html&source=SDK
- Wwise Introduction, What are Game Syncs:
  https://www.audiokinetic.com/library/edge/?id=what_are_game_syncs&source=WwiseFundamentalApproach
- Wwise 2025.1.4 Help, Understanding RTPCs:
  https://www.audiokinetic.com/en/public-library/2025.1.4_9062/?id=understanding_rtpcs_in_wwise&source=Help
- Wwise 2025.1.4 Help, Working with Switches:
  https://www.audiokinetic.com/en/public-library/2025.1.4_9062/?id=working_with_switches&source=Help
- Wwise 2025.1.4 SDK, Spatial Audio Geometry:
  https://www.audiokinetic.com/en/public-library/2025.1.4_9062/?id=spatial_audio_apigeometry.html&source=SDK
- Wwise 2025.1.4 Unreal Integration, WAAPI:
  https://www.audiokinetic.com/en/public-library/2025.1.4_9062/?id=using_features_waapi.html&source=UE4
- Wwise 2025.1 release notes:
  https://www.audiokinetic.com/en/library/edge/?id=releasenotes.html&source=SDK

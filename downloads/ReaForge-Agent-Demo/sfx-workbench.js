(function () {
  const historyKey = "reaforge-sfx-history-v2";
  const sampleRates = [44100, 22050, 11025, 8000];
  const bitDepths = [16, 8];
  const waveforms = [
    { value: "square", label: "方波", detail: "街机味最强，适合金币、菜单和跳跃。" },
    { value: "sawtooth", label: "锯齿", detail: "更亮更硬，适合激光和切割感。" },
    { value: "sine", label: "正弦", detail: "更圆润，适合提示音和能量感。" },
    { value: "noise", label: "噪声", detail: "颗粒更粗，适合爆炸和命中。" }
  ];
  const terrains = [
    { value: "snow", label: "雪地" },
    { value: "grass", label: "草地" },
    { value: "dirt", label: "泥土" },
    { value: "gravel", label: "碎石" }
  ];

  const defaultParams = {
    engine: "sfxr",
    waveform: "square",
    footstepTerrain: "dirt",
    footstepHeel: 0.5,
    footstepRoll: 0.5,
    footstepBall: 0.5,
    footstepSwiftness: 0.5,
    attack: 0,
    sustain: 0.18,
    sustainPunch: 0.28,
    decay: 0.26,
    startFrequency: 0.42,
    minFrequency: 0,
    slide: 0,
    deltaSlide: 0,
    vibratoDepth: 0,
    vibratoSpeed: 0,
    changeAmount: 0,
    changeSpeed: 0,
    squareDuty: 0.5,
    dutySweep: 0,
    repeatSpeed: 0,
    phaserOffset: 0,
    phaserSweep: 0,
    lowPassCutoff: 1,
    lowPassSweep: 0,
    lowPassResonance: 0,
    highPassCutoff: 0,
    highPassSweep: 0,
    masterVolume: 0.64
  };

  const presets = [
    ["random", "随机", "生成一个随机复古游戏音效"],
    ["pickupCoin", "金币", "生成一个金币拾取音效，短促明亮"],
    ["laserShoot", "激光", "生成一个激光射击音效，尖锐下滑"],
    ["explosion", "爆炸", "生成一个爆炸音效，低频、有颗粒感"],
    ["powerup", "升级", "生成一个能量升级音效，上扬、有奖励感"],
    ["hitHurt", "受击", "生成一个受击或伤害反馈音效"],
    ["jump", "跳跃", "生成一个平台跳跃音效，轻快上扬"],
    ["footstepSnow", "雪地脚步", "生成一个松软雪地脚步声"],
    ["footstepGrass", "草地脚步", "生成一个草叶沙沙脚步声"],
    ["footstepDirt", "泥土脚步", "生成一个干土踩踏脚步声"],
    ["footstepGravel", "碎石脚步", "生成一个碎石颗粒脚步声"],
    ["click", "点击", "生成一个 UI 点击声，短促清晰"],
    ["blipSelect", "选择", "生成一个菜单选择 blip 音效"],
    ["synth", "合成器", "生成一个复古合成器提示音"],
    ["tone", "纯音", "生成一个简洁纯音提示"],
    ["mutate", "变异", "基于当前音色轻微变异，生成新版本"]
  ].map(([id, label, prompt]) => ({ id, label, prompt }));

  const groups = [
    ["envelope", "轮廓 Envelope", [
      ["attack", "起音", "控制起音是否更柔和。", 0, 1],
      ["sustain", "保持", "控制主体时长。", 0, 1],
      ["sustainPunch", "冲击", "增加瞬态冲击和街机感。", 0, 1],
      ["decay", "衰减", "控制尾音时长。", 0, 1]
    ]],
    ["frequency", "频率 Frequency", [
      ["startFrequency", "起始频率", "音高起点。", 0, 1],
      ["minFrequency", "最低频率", "音高滑落下限。", 0, 1],
      ["slide", "滑音", "正值上滑，负值下滑。", -1, 1],
      ["deltaSlide", "滑音加速度", "让滑音逐渐加快或变慢。", -1, 1]
    ]],
    ["modulation", "调制 Modulation", [
      ["vibratoDepth", "颤音深度", "音高抖动幅度。", 0, 1],
      ["vibratoSpeed", "颤音速度", "音高抖动速度。", 0, 1],
      ["changeAmount", "音阶跳变", "中途改变音高。", -1, 1],
      ["changeSpeed", "跳变时间", "控制音高跳变发生的时刻。", 0, 1]
    ]],
    ["texture", "纹理 Texture", [
      ["squareDuty", "方波占空比", "改变方波粗细。", 0, 1],
      ["dutySweep", "占空比扫动", "让波形纹理动态变化。", -1, 1],
      ["repeatSpeed", "重复速度", "制造连续触发。", 0, 1],
      ["phaserOffset", "相位偏移", "制造空洞或金属质感。", -1, 1],
      ["phaserSweep", "相位扫动", "让相位效果随时间移动。", -1, 1]
    ]],
    ["filter", "滤波 Filter", [
      ["lowPassCutoff", "低通截止", "越低越闷，越高越亮。", 0, 1],
      ["lowPassSweep", "低通扫动", "让亮度随时间变化。", -1, 1],
      ["lowPassResonance", "低通共振", "突出截止频率附近的尖锐感。", 0, 1],
      ["highPassCutoff", "高通截止", "去掉低频浑浊。", 0, 1],
      ["highPassSweep", "高通扫动", "让低频削减动态变化。", -1, 1],
      ["masterVolume", "音量", "控制导出响度。", 0, 1]
    ]],
    ["footstep", "脚步动态 Footsteppr", [
      ["footstepHeel", "脚跟", "脚跟落地冲击。", 0, 1],
      ["footstepRoll", "脚掌滚动", "脚步中段摩擦。", 0, 1],
      ["footstepBall", "前掌", "前掌离地细节。", 0, 1],
      ["footstepSwiftness", "速度", "越高越短促。", 0, 1]
    ]]
  ].map(([id, title, controls]) => ({ id, title, controls }));

  const state = {
    params: { ...defaultParams },
    presetId: "click",
    sampleRate: 44100,
    bitDepth: 16,
    assets: [],
    currentIndex: 0,
    objectUrl: "",
    audioContext: null,
    history: []
  };

  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => Array.from(document.querySelectorAll(selector));
  const clamp = (value, min, max) => Math.min(Math.max(Number.isFinite(value) ? value : min, min), max);
  const rnd = (min, max) => min + Math.random() * (max - min);
  const rateLabel = (value) => (value >= 1000 ? `${value / 1000}k` : `${value}`);
  const bytes = (value) => (value < 1024 ? `${value} B` : value < 1048576 ? `${(value / 1024).toFixed(1)} KB` : `${(value / 1048576).toFixed(2)} MB`);

  function esc(value) {
    return String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
  }

  function normalize(input = {}) {
    const next = { ...defaultParams, ...input };
    next.engine = next.engine === "footsteppr" ? "footsteppr" : "sfxr";
    if (!waveforms.some((item) => item.value === next.waveform)) next.waveform = "square";
    if (!terrains.some((item) => item.value === next.footstepTerrain)) next.footstepTerrain = "dirt";
    for (const group of groups) {
      for (const [key, , , min, max] of group.controls) next[key] = clamp(Number(next[key]), min, max);
    }
    return next;
  }

  function mutate(params) {
    const next = { ...params };
    for (const group of groups) {
      for (const [key, , , min, max] of group.controls) {
        const spread = key.startsWith("footstep") ? 0.12 : 0.16;
        next[key] = clamp(Number(next[key]) + rnd(-spread, spread), min, max);
      }
    }
    return normalize(next);
  }

  function preset(id, base = state.params) {
    const p = (values) => normalize({ ...defaultParams, ...values });
    if (id === "random") {
      return p({ waveform: waveforms[Math.floor(Math.random() * waveforms.length)].value, attack: rnd(0, 0.12), sustain: rnd(0.05, 0.44), sustainPunch: Math.random(), decay: rnd(0.08, 0.52), startFrequency: rnd(0.12, 0.95), minFrequency: Math.random() * 0.3, slide: rnd(-0.65, 0.42), deltaSlide: rnd(-0.22, 0.22), vibratoDepth: Math.random() * 0.7, vibratoSpeed: Math.random() * 0.8, changeAmount: rnd(-0.7, 0.7), changeSpeed: Math.random() * 0.9, squareDuty: Math.random(), dutySweep: rnd(-0.4, 0.4), repeatSpeed: Math.random() * 0.7, phaserOffset: rnd(-0.8, 0.8), phaserSweep: rnd(-0.3, 0.3), lowPassCutoff: rnd(0.2, 1), lowPassSweep: rnd(-0.25, 0.18), lowPassResonance: Math.random() * 0.7, highPassCutoff: Math.random() * 0.25, highPassSweep: rnd(-0.12, 0.1), masterVolume: rnd(0.38, 0.72) });
    }
    if (id === "pickupCoin") return p({ waveform: Math.random() > 0.5 ? "square" : "sine", sustain: rnd(0.04, 0.12), sustainPunch: rnd(0.35, 0.8), decay: rnd(0.08, 0.16), startFrequency: rnd(0.66, 0.92), changeAmount: rnd(0.18, 0.42), changeSpeed: rnd(0.18, 0.38), squareDuty: rnd(0.25, 0.58), lowPassCutoff: 0.96, highPassCutoff: rnd(0.02, 0.08), masterVolume: 0.54 });
    if (id === "laserShoot") return p({ waveform: "sawtooth", sustain: rnd(0.08, 0.22), sustainPunch: rnd(0.12, 0.34), decay: rnd(0.14, 0.34), startFrequency: rnd(0.48, 0.92), minFrequency: rnd(0.02, 0.16), slide: rnd(-0.72, -0.24), vibratoDepth: rnd(0, 0.24), vibratoSpeed: rnd(0.2, 0.62), squareDuty: rnd(0.05, 0.4), dutySweep: rnd(-0.34, 0.18), phaserOffset: rnd(-0.45, 0.45), highPassCutoff: rnd(0.05, 0.16), masterVolume: 0.56 });
    if (id === "explosion") return p({ waveform: "noise", sustain: rnd(0.18, 0.44), sustainPunch: rnd(0.12, 0.44), decay: rnd(0.24, 0.62), startFrequency: rnd(0.06, 0.22), minFrequency: 0, slide: rnd(-0.38, -0.08), repeatSpeed: rnd(0.02, 0.16), phaserOffset: rnd(-0.4, 0.4), lowPassCutoff: rnd(0.2, 0.52), lowPassSweep: rnd(-0.12, -0.02), lowPassResonance: rnd(0.2, 0.55), highPassCutoff: rnd(0.02, 0.12), masterVolume: 0.66 });
    if (id === "powerup") return p({ waveform: Math.random() > 0.5 ? "square" : "sawtooth", sustain: rnd(0.14, 0.28), sustainPunch: rnd(0.18, 0.45), decay: rnd(0.16, 0.3), startFrequency: rnd(0.24, 0.44), slide: rnd(0.18, 0.42), changeAmount: rnd(0.08, 0.32), changeSpeed: rnd(0.18, 0.42), squareDuty: rnd(0.2, 0.6), dutySweep: rnd(0.04, 0.2), lowPassCutoff: 0.9, masterVolume: 0.56 });
    if (id === "hitHurt") return p({ waveform: Math.random() > 0.5 ? "noise" : "square", sustain: rnd(0.02, 0.12), sustainPunch: rnd(0.2, 0.55), decay: rnd(0.08, 0.2), startFrequency: rnd(0.26, 0.68), slide: rnd(-0.44, -0.08), highPassCutoff: rnd(0.06, 0.18), masterVolume: 0.62 });
    if (id === "jump") return p({ waveform: "square", sustain: rnd(0.08, 0.16), sustainPunch: rnd(0.12, 0.28), decay: rnd(0.12, 0.24), startFrequency: rnd(0.38, 0.62), slide: rnd(0.18, 0.42), squareDuty: rnd(0.25, 0.52), lowPassCutoff: 0.9, masterVolume: 0.5 });
    if (id === "footstepSnow") return p({ engine: "footsteppr", footstepTerrain: "snow", footstepHeel: 0.45, footstepRoll: 0.62, footstepBall: 0.38, footstepSwiftness: 0.46, masterVolume: 0.64 });
    if (id === "footstepGrass") return p({ engine: "footsteppr", footstepTerrain: "grass", footstepHeel: 0.36, footstepRoll: 0.72, footstepBall: 0.52, footstepSwiftness: 0.58, masterVolume: 0.58 });
    if (id === "footstepDirt") return p({ engine: "footsteppr", footstepTerrain: "dirt", footstepHeel: 0.62, footstepRoll: 0.48, footstepBall: 0.46, footstepSwiftness: 0.52, masterVolume: 0.62 });
    if (id === "footstepGravel") return p({ engine: "footsteppr", footstepTerrain: "gravel", footstepHeel: 0.72, footstepRoll: 0.55, footstepBall: 0.64, footstepSwiftness: 0.5, masterVolume: 0.6 });
    if (id === "click") return p({ waveform: "square", sustain: rnd(0.01, 0.04), sustainPunch: rnd(0.18, 0.48), decay: rnd(0.01, 0.06), startFrequency: rnd(0.42, 0.78), highPassCutoff: rnd(0.1, 0.28), masterVolume: 0.5 });
    if (id === "blipSelect") return p({ waveform: "sine", sustain: rnd(0.02, 0.08), sustainPunch: rnd(0.08, 0.3), decay: rnd(0.04, 0.12), startFrequency: rnd(0.44, 0.82), changeAmount: rnd(0.08, 0.28), changeSpeed: rnd(0.15, 0.4), masterVolume: 0.5 });
    if (id === "synth") return p({ waveform: Math.random() > 0.5 ? "sawtooth" : "square", attack: rnd(0.02, 0.1), sustain: rnd(0.22, 0.54), decay: rnd(0.22, 0.54), startFrequency: rnd(0.16, 0.68), vibratoDepth: rnd(0.04, 0.24), vibratoSpeed: rnd(0.2, 0.76), lowPassCutoff: rnd(0.42, 0.86), masterVolume: 0.48 });
    if (id === "tone") return p({ waveform: "sine", attack: rnd(0.01, 0.08), sustain: rnd(0.38, 0.62), sustainPunch: 0, decay: rnd(0.18, 0.42), startFrequency: rnd(0.18, 0.82), lowPassCutoff: 1, masterVolume: 0.42 });
    if (id === "mutate") return mutate(base);
    return p({});
  }

  function inferPreset(text) {
    const lower = text.toLowerCase();
    if (/雪|snow/.test(lower)) return "footstepSnow";
    if (/草|grass/.test(lower)) return "footstepGrass";
    if (/碎石|gravel|石子/.test(lower)) return "footstepGravel";
    if (/脚步|footstep|泥|stone|石板/.test(lower)) return "footstepDirt";
    if (/金币|coin|拾取|pickup/.test(lower)) return "pickupCoin";
    if (/激光|laser|射击|shoot/.test(lower)) return "laserShoot";
    if (/爆炸|explosion|炸/.test(lower)) return "explosion";
    if (/升级|power|奖励|能量/.test(lower)) return "powerup";
    if (/受击|hit|hurt|伤害/.test(lower)) return "hitHurt";
    if (/跳|jump/.test(lower)) return "jump";
    if (/选择|select|blip/.test(lower)) return "blipSelect";
    if (/合成|synth|魔法|技能/.test(lower)) return "synth";
    if (/纯音|tone/.test(lower)) return "tone";
    if (/随机|random/.test(lower)) return "random";
    return "click";
  }

  function freq(value) {
    return 32 * 2 ** (clamp(value, 0, 1) * 6.5);
  }

  function curve(value) {
    const safe = clamp(value, -1, 1);
    return Math.sign(safe) * Math.abs(safe) ** 3;
  }

  function noise(index, seed) {
    const value = Math.sin((index + 1) * (seed * 12.9898 + 78.233)) * 43758.5453;
    return (value - Math.floor(value)) * 2 - 1;
  }

  function wave(type, phase, duty, n) {
    const unit = ((phase / (Math.PI * 2)) % 1 + 1) % 1;
    if (type === "square") return unit < duty ? 1 : -1;
    if (type === "sawtooth") return 1 - unit * 2;
    if (type === "sine") return Math.sin(phase);
    return n;
  }

  function synthFootstep(params, sampleRate, bitDepth) {
    const duration = 0.1 + 0.7 * (1 - params.footstepSwiftness);
    const length = Math.max(1, Math.floor(duration * sampleRate));
    const samples = new Float32Array(length);
    let peak = 0;
    let clipped = 0;
    const lobes = [
      { at: 0.12, gain: params.footstepHeel },
      { at: 0.46, gain: params.footstepRoll },
      { at: 0.78, gain: params.footstepBall }
    ];
    for (let i = 0; i < length; i += 1) {
      const t = i / sampleRate;
      const p = t / duration;
      const n = noise(i, 19 + params.masterVolume * 100);
      let impact = 0;
      for (const lobe of lobes) impact += Math.max(0, 1 - Math.abs(p - lobe.at) * 7) ** 2 * lobe.gain;
      let material = n * 0.4;
      if (params.footstepTerrain === "snow") material = n * 0.18 + Math.sin(t * 690) * 0.08;
      if (params.footstepTerrain === "grass") material = n * 0.34 + Math.sin(t * 16336) * 0.06;
      if (params.footstepTerrain === "gravel") material = Math.sign(n) * Math.abs(n) ** 0.45 * 0.62 + Math.sin(t * 5654) * 0.12;
      const raw = material * impact * params.masterVolume * 4;
      const value = clamp(raw, -1, 1);
      if (Math.abs(raw) > 1) clipped += 1;
      peak = Math.max(peak, Math.abs(value));
      samples[i] = value;
    }
    return makeRendered(samples, sampleRate, bitDepth, clipped, peak);
  }

  function synth(params, sampleRate, bitDepth) {
    params = normalize(params);
    if (params.engine === "footsteppr") return synthFootstep(params, sampleRate, bitDepth);
    const attack = params.attack * 0.4;
    const sustain = 0.02 + params.sustain * 1.2;
    const decay = params.decay * 1.8;
    const duration = Math.max(0.18, attack + sustain + decay);
    const length = Math.max(1, Math.floor(duration * sampleRate));
    const samples = new Float32Array(length);
    let f = freq(params.startFrequency);
    const minF = Math.min(f, freq(params.minFrequency));
    let slide = curve(params.slide) * 0.00008 * sampleRate;
    const deltaSlide = curve(params.deltaSlide) * 0.00000008 * sampleRate;
    let duty = clamp(0.05 + params.squareDuty * 0.9, 0.05, 0.95);
    const dutySweep = params.dutySweep * 0.00004 * sampleRate;
    const repeat = params.repeatSpeed > 0.01 ? Math.floor(sampleRate * (0.12 + (1 - params.repeatSpeed) * 1.48)) : 0;
    const changeTime = params.changeSpeed > 0.01 ? Math.floor(sampleRate * (0.05 + (1 - params.changeSpeed) * 1.3)) : 0;
    const change = params.changeAmount >= 0 ? 1 + params.changeAmount * 1.5 : 1 / (1 + Math.abs(params.changeAmount) * 1.5);
    const delay = new Float32Array(2048);
    let delayIndex = 0;
    let phase = 0;
    let lp = 0;
    let hp = 0;
    let prev = 0;
    let peak = 0;
    let clipped = 0;
    for (let i = 0; i < length; i += 1) {
      if (repeat && i > 0 && i % repeat === 0) {
        f = freq(params.startFrequency);
        slide = curve(params.slide) * 0.00008 * sampleRate;
        phase = 0;
      }
      if (changeTime && i === changeTime) f *= change;
      const t = i / sampleRate;
      const env = t < attack ? t / Math.max(attack, 0.0001) : t < attack + sustain ? 1 + (1 - (t - attack) / Math.max(sustain, 0.0001)) * params.sustainPunch * 0.8 : Math.max(0, 1 - (t - attack - sustain) / Math.max(decay, 0.0001));
      const vibrato = 1 + Math.sin(t * (0.5 + params.vibratoSpeed * 18) * Math.PI * 2) * params.vibratoDepth * 0.35;
      phase += (Math.PI * 2 * Math.max(8, f) * vibrato) / sampleRate;
      duty = clamp(duty + dutySweep, 0.05, 0.95);
      let value = wave(params.waveform, phase, duty, noise(i, 23 + params.startFrequency * 1000)) * env;
      f = Math.max(minF, f * (1 + slide));
      slide += deltaSlide;
      const lpCut = clamp(0.02 + params.lowPassCutoff ** 2 * 0.48 + params.lowPassSweep * (i / length) * 0.22, 0.02, 1);
      lp += (value - lp) * lpCut;
      lp *= clamp(1 - params.lowPassResonance * 0.4, 0.45, 0.995);
      const hpCut = clamp(0.999 - params.highPassCutoff ** 2 * 0.94 - params.highPassSweep * (i / length) * 0.22, 0.02, 0.999);
      hp = lp - prev + hpCut * hp;
      prev = lp;
      const phaserDelay = Math.floor(Math.abs(params.phaserOffset * 1024 + params.phaserSweep * i * 0.3)) % delay.length;
      const delayed = delay[(delayIndex - phaserDelay + delay.length) % delay.length] || 0;
      delay[delayIndex] = hp;
      delayIndex = (delayIndex + 1) % delay.length;
      const raw = (hp + delayed * 0.55) * params.masterVolume;
      if (Math.abs(raw) > 1) clipped += 1;
      const out = clamp(raw, -1, 1);
      peak = Math.max(peak, Math.abs(out));
      samples[i] = out;
    }
    return makeRendered(samples, sampleRate, bitDepth, clipped, peak);
  }

  function makeRendered(samples, sampleRate, bitDepth, clipped, peak) {
    return {
      samples,
      sampleRate,
      duration: samples.length / sampleRate,
      stats: {
        durationSeconds: samples.length / sampleRate,
        samples: samples.length,
        peak,
        clippedSamples: clipped,
        estimatedByteSize: 44 + samples.length * (bitDepth / 8)
      }
    };
  }

  function encodeWavLocal(samples, sampleRate, bitDepth) {
    const bytesPerSample = bitDepth / 8;
    const dataSize = samples.length * bytesPerSample;
    const buffer = new ArrayBuffer(44 + dataSize);
    const view = new DataView(buffer);
    const write = (offset, text) => [...text].forEach((char, index) => view.setUint8(offset + index, char.charCodeAt(0)));
    write(0, "RIFF");
    view.setUint32(4, 36 + dataSize, true);
    write(8, "WAVE");
    write(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * bytesPerSample, true);
    view.setUint16(32, bytesPerSample, true);
    view.setUint16(34, bitDepth, true);
    write(36, "data");
    view.setUint32(40, dataSize, true);
    let offset = 44;
    for (const sample of samples) {
      const safe = clamp(sample, -1, 1);
      if (bitDepth === 16) {
        view.setInt16(offset, safe < 0 ? safe * 0x8000 : safe * 0x7fff, true);
        offset += 2;
      } else {
        view.setUint8(offset, clamp(Math.round((safe * 0.5 + 0.5) * 255), 0, 255));
        offset += 1;
      }
    }
    return new Blob([buffer], { type: "audio/wav" });
  }

  function assetName(index = 0) {
    const label = presets.find((item) => item.id === state.presetId)?.label ?? "Custom";
    return `SFX_${label.replace(/\s+/g, "_")}_${String(index + 1).padStart(2, "0")}`;
  }

  function buildAsset(params, index) {
    const rendered = synth(params, state.sampleRate, state.bitDepth);
    return {
      ...rendered,
      params: normalize(params),
      bitDepth: state.bitDepth,
      blob: encodeWavLocal(rendered.samples, state.sampleRate, state.bitDepth),
      name: assetName(index)
    };
  }

  function draw(asset) {
    const canvas = $("#sfxWaveform");
    if (!canvas || !asset) return;
    const ctx = canvas.getContext("2d");
    const width = canvas.width;
    const height = canvas.height;
    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = "#111312";
    ctx.fillRect(0, 0, width, height);
    ctx.strokeStyle = "rgba(246,241,232,.08)";
    for (let x = 0; x < width; x += 48) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, height);
      ctx.stroke();
    }
    ctx.strokeStyle = "#31c6c4";
    ctx.lineWidth = 2;
    ctx.beginPath();
    const step = Math.max(1, Math.floor(asset.samples.length / width));
    for (let x = 0; x < width; x += 1) {
      let min = 1;
      let max = -1;
      for (let i = 0; i < step; i += 1) {
        const sample = asset.samples[x * step + i] || 0;
        min = Math.min(min, sample);
        max = Math.max(max, sample);
      }
      ctx.moveTo(x, height / 2 + min * height * 0.42);
      ctx.lineTo(x, height / 2 + max * height * 0.42);
    }
    ctx.stroke();
    ctx.fillStyle = "rgba(242,173,60,.88)";
    ctx.font = "700 14px sans-serif";
    ctx.fillText(`${asset.name}.wav`, 18, 28);
  }

  function renderStats(asset) {
    const stats = asset.stats;
    $("#sfxStats").innerHTML = [
      ["时长", `${stats.durationSeconds.toFixed(2)}s`],
      ["采样", stats.samples.toLocaleString()],
      ["峰值", stats.peak.toFixed(2)],
      ["削波", stats.clippedSamples.toLocaleString()],
      ["大小", bytes(stats.estimatedByteSize)]
    ].map(([label, value]) => `<div><span>${label}</span><strong>${value}</strong></div>`).join("");
  }

  function setCurrent(index) {
    const asset = state.assets[index];
    if (!asset) return;
    state.currentIndex = index;
    draw(asset);
    renderStats(asset);
    if (state.objectUrl) URL.revokeObjectURL(state.objectUrl);
    state.objectUrl = URL.createObjectURL(asset.blob);
    $("#downloadSfx").href = state.objectUrl;
    $("#downloadSfx").download = `${asset.name}.wav`;
    $$(".asset-item").forEach((item, itemIndex) => item.classList.toggle("active", itemIndex === index));
    syncJson();
  }

  function renderAssets() {
    $("#sfxAssetList").innerHTML = state.assets.map((asset, index) => `
      <div class="asset-item ${index === state.currentIndex ? "active" : ""}">
        <div><strong>${esc(asset.name)}</strong><span>${asset.params.engine} / ${asset.stats.durationSeconds.toFixed(2)}s / ${rateLabel(asset.sampleRate)} / ${asset.bitDepth} bit</span></div>
        <button type="button" data-sfx-index="${index}" aria-label="试听 ${esc(asset.name)}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7Z" /></svg></button>
      </div>`).join("");
    $$("[data-sfx-index]").forEach((button) => button.addEventListener("click", () => {
      setCurrent(Number(button.dataset.sfxIndex));
      playCurrentSfx();
    }));
  }

  function status(message) {
    const node = $("#sfxStatus");
    if (node) node.textContent = message;
  }

  function syncUi() {
    $$("[data-sfx-preset]").forEach((button) => button.classList.toggle("active", button.dataset.sfxPreset === state.presetId));
    $$("[data-sfx-engine]").forEach((button) => button.classList.toggle("active", button.dataset.sfxEngine === state.params.engine));
    $$("[data-sfx-waveform]").forEach((button) => button.classList.toggle("active", button.dataset.sfxWaveform === state.params.waveform));
    $$("[data-sfx-terrain]").forEach((button) => button.classList.toggle("active", button.dataset.sfxTerrain === state.params.footstepTerrain));
    $$("[data-sfx-sample-rate]").forEach((button) => button.classList.toggle("active", Number(button.dataset.sfxSampleRate) === state.sampleRate));
    $$("[data-sfx-bit-depth]").forEach((button) => button.classList.toggle("active", Number(button.dataset.sfxBitDepth) === state.bitDepth));
    $$("[data-sfx-param]").forEach((input) => {
      input.value = state.params[input.dataset.sfxParam];
      const output = $(`[data-sfx-value="${input.dataset.sfxParam}"]`);
      if (output) output.textContent = Number(input.value).toFixed(2);
    });
    $("#sfxIntensity").value = Math.round(state.params.masterVolume * 100);
    $("#sfxIntensityValue").textContent = $("#sfxIntensity").value;
    $("#sfxBadge").textContent = `${rateLabel(state.sampleRate)} / ${state.bitDepth} bit`;
    const label = presets.find((item) => item.id === state.presetId)?.label ?? "自定义";
    const detail = state.params.engine === "footsteppr" ? terrains.find((item) => item.value === state.params.footstepTerrain)?.label : waveforms.find((item) => item.value === state.params.waveform)?.label;
    $("#sfxIntent").textContent = `${label} / ${state.params.engine} / ${detail}`;
    $("#sfxHandoff").innerHTML = [
      `AI 将需求映射为 ${label}，选择 ${state.params.engine} 合成策略`,
      `生成 ${state.assets.length} 个变体，统一命名为 ${assetName(0).replace(/_01$/, "_##")}`,
      "当前变体可导出 WAV/JSON/MP3/OGG，也可加入 REAPER 导入队列"
    ].map((item) => `<li>${esc(item)}</li>`).join("");
  }

  function syncJson() {
    const editor = $("#sfxJsonEditor");
    if (!editor) return;
    editor.value = JSON.stringify({ presetId: state.presetId, sampleRate: state.sampleRate, bitDepth: state.bitDepth, params: state.params }, null, 2);
  }

  function regenerate(silent = false) {
    const count = Number($("#sfxVariations")?.value ?? 3);
    state.assets = Array.from({ length: count }, (_, index) => buildAsset(index === 0 ? state.params : mutate(state.params), index));
    state.currentIndex = 0;
    renderAssets();
    setCurrent(0);
    syncUi();
    if (!silent && typeof appendMessage === "function") appendMessage("agent", `SFX Lab 已生成 ${state.assets.length} 个可试听变体，可播放、保存、导出或加入 REAPER 队列。`);
  }

  function applyPreset(id, keepPrompt = false) {
    const item = presets.find((entry) => entry.id === id) ?? presets[0];
    state.presetId = item.id;
    state.params = preset(item.id, state.params);
    if (!keepPrompt) $("#sfxPrompt").value = item.prompt;
    status(`已生成「${item.label}」预设。`);
    regenerate(false);
  }

  window.playCurrentSfx = function playCurrentSfx() {
    const asset = state.assets[state.currentIndex];
    if (!asset) return;
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) return;
    state.audioContext ||= new AudioContextClass();
    const buffer = state.audioContext.createBuffer(1, asset.samples.length, asset.sampleRate);
    buffer.copyToChannel(asset.samples, 0);
    const source = state.audioContext.createBufferSource();
    source.buffer = buffer;
    source.connect(state.audioContext.destination);
    source.start();
    status(`正在试听「${asset.name}」。`);
  };

  function download(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function compressedBlob(asset, format) {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass || typeof MediaRecorder === "undefined") return null;
    const candidates = format === "ogg" ? ["audio/ogg;codecs=opus", "audio/webm;codecs=opus"] : ["audio/mpeg", "audio/webm;codecs=opus"];
    const mimeType = candidates.find((type) => MediaRecorder.isTypeSupported(type));
    if (!mimeType) return null;
    const context = new AudioContextClass({ sampleRate: asset.sampleRate });
    const destination = context.createMediaStreamDestination();
    const buffer = context.createBuffer(1, asset.samples.length, asset.sampleRate);
    buffer.copyToChannel(asset.samples, 0);
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.connect(destination);
    const chunks = [];
    const recorder = new MediaRecorder(destination.stream, { mimeType });
    recorder.ondataavailable = (event) => event.data.size && chunks.push(event.data);
    const done = new Promise((resolve) => (recorder.onstop = resolve));
    recorder.start();
    source.start();
    source.onended = () => recorder.stop();
    await done;
    await context.close();
    return new Blob(chunks, { type: mimeType });
  }

  async function exportAsset(asset, format, filename = asset.name) {
    if (format === "json") {
      download(new Blob([JSON.stringify({ name: asset.name, presetId: state.presetId, sampleRate: asset.sampleRate, bitDepth: asset.bitDepth, params: asset.params }, null, 2)], { type: "application/json" }), `${filename}.json`);
      status("参数 JSON 已导出。");
      return;
    }
    if (format === "wav") {
      download(asset.blob, `${filename}.wav`);
      status("WAV 已导出。");
      return;
    }
    const blob = await compressedBlob(asset, format);
    if (blob) {
      download(blob, `${filename}.${format}`);
      status(`${format.toUpperCase()} 已由浏览器编码导出。`);
    } else {
      download(asset.blob, `${filename}.wav`);
      status(`${format.toUpperCase()} 编码器不可用，已安全回退导出 WAV。`);
    }
  }

  function loadHistory() {
    try {
      state.history = JSON.parse(localStorage.getItem(historyKey) || "[]").map((item) => ({ ...item, params: normalize(item.params) }));
    } catch {
      state.history = [];
    }
  }

  function saveHistory() {
    try {
      localStorage.setItem(historyKey, JSON.stringify(state.history));
    } catch {}
  }

  function saveCurrent() {
    const asset = state.assets[state.currentIndex];
    if (!asset) return;
    state.history = [{ id: crypto?.randomUUID?.() ?? `sfx-${Date.now()}`, name: asset.name, savedAt: new Date().toISOString(), presetId: state.presetId, params: asset.params, sampleRate: state.sampleRate, bitDepth: state.bitDepth }, ...state.history].slice(0, 20);
    saveHistory();
    renderHistory();
    status(`已保存「${asset.name}」到历史记录。`);
  }

  function loadHistoryItem(id) {
    const item = state.history.find((entry) => entry.id === id);
    if (!item) return;
    state.presetId = item.presetId;
    state.params = normalize(item.params);
    state.sampleRate = sampleRates.includes(item.sampleRate) ? item.sampleRate : 44100;
    state.bitDepth = bitDepths.includes(item.bitDepth) ? item.bitDepth : 16;
    regenerate(true);
    status(`已加载历史音色「${item.name}」。`);
  }

  function renderHistory() {
    const list = $("#sfxHistoryList");
    if (!list) return;
    if (!state.history.length) {
      list.innerHTML = `<div class="history-empty"><strong>暂无历史</strong><span>点击“保存到历史”后会出现在这里。</span></div>`;
      return;
    }
    list.innerHTML = state.history.map((item) => `<article class="history-item"><div><strong>${esc(item.name)}</strong><span>${new Date(item.savedAt).toLocaleString()} / ${rateLabel(item.sampleRate)} / ${item.bitDepth} bit</span></div><div class="history-actions"><button type="button" data-history-load="${item.id}">载入</button><button type="button" data-history-play="${item.id}">播放</button><button type="button" data-history-export="${item.id}">导出</button><button type="button" data-history-rename="${item.id}">改名</button><button type="button" data-history-delete="${item.id}">删除</button></div></article>`).join("");
    $$("[data-history-load]").forEach((button) => button.addEventListener("click", () => loadHistoryItem(button.dataset.historyLoad)));
    $$("[data-history-play]").forEach((button) => button.addEventListener("click", () => { loadHistoryItem(button.dataset.historyPlay); window.playCurrentSfx(); }));
    $$("[data-history-export]").forEach((button) => button.addEventListener("click", () => {
      const item = state.history.find((entry) => entry.id === button.dataset.historyExport);
      if (!item) return;
      exportAsset({ ...buildAsset(item.params, 0), name: item.name }, "wav", item.name);
    }));
    $$("[data-history-rename]").forEach((button) => button.addEventListener("click", () => {
      const item = state.history.find((entry) => entry.id === button.dataset.historyRename);
      const next = item && prompt("重命名历史音效", item.name);
      if (!next?.trim()) return;
      item.name = next.trim().replace(/[\\/:*?"<>|]+/g, "-");
      saveHistory();
      renderHistory();
    }));
    $$("[data-history-delete]").forEach((button) => button.addEventListener("click", () => {
      state.history = state.history.filter((entry) => entry.id !== button.dataset.historyDelete);
      saveHistory();
      renderHistory();
    }));
  }

  async function exportHistoryZip() {
    if (!state.history.length) return;
    const files = [];
    for (const item of state.history) {
      const asset = buildAsset(item.params, 0);
      files.push({ name: `${item.name}.wav`, data: new Uint8Array(await asset.blob.arrayBuffer()) });
      files.push({ name: `${item.name}.json`, data: new TextEncoder().encode(JSON.stringify(item, null, 2)) });
    }
    const zip = makeZip(files);
    download(zip, "ReaForge-SFX-History.zip");
  }

  function makeZip(files) {
    const local = [];
    const central = [];
    let offset = 0;
    const encoder = new TextEncoder();
    for (const file of files) {
      const name = encoder.encode(file.name);
      const data = file.data;
      const header = new Uint8Array(30 + name.length);
      const view = new DataView(header.buffer);
      view.setUint32(0, 0x04034b50, true);
      view.setUint16(4, 20, true);
      view.setUint16(6, 2048, true);
      view.setUint16(8, 0, true);
      view.setUint32(14, crc32(data), true);
      view.setUint32(18, data.length, true);
      view.setUint32(22, data.length, true);
      view.setUint16(26, name.length, true);
      header.set(name, 30);
      local.push(header, data);
      const cent = new Uint8Array(46 + name.length);
      const cview = new DataView(cent.buffer);
      cview.setUint32(0, 0x02014b50, true);
      cview.setUint16(4, 20, true);
      cview.setUint16(6, 20, true);
      cview.setUint16(8, 2048, true);
      cview.setUint32(16, crc32(data), true);
      cview.setUint32(20, data.length, true);
      cview.setUint32(24, data.length, true);
      cview.setUint16(28, name.length, true);
      cview.setUint32(42, offset, true);
      cent.set(name, 46);
      central.push(cent);
      offset += header.length + data.length;
    }
    const centralSize = central.reduce((sum, part) => sum + part.length, 0);
    const end = new Uint8Array(22);
    const eview = new DataView(end.buffer);
    eview.setUint32(0, 0x06054b50, true);
    eview.setUint16(8, files.length, true);
    eview.setUint16(10, files.length, true);
    eview.setUint32(12, centralSize, true);
    eview.setUint32(16, offset, true);
    return new Blob([...local, ...central, end], { type: "application/zip" });
  }

  function crc32(bytes) {
    let crc = -1;
    for (const byte of bytes) {
      crc ^= byte;
      for (let i = 0; i < 8; i += 1) crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1));
    }
    return (crc ^ -1) >>> 0;
  }

  function renderWorkbench() {
    $("#sfxPresetGrid").innerHTML = presets.map((item) => `<button type="button" data-sfx-preset="${item.id}">${item.label}</button>`).join("");
    $("#sfxWaveformChoices").innerHTML = waveforms.map((item) => `<button type="button" data-sfx-waveform="${item.value}"><strong>${item.label}</strong><span>${item.detail}</span></button>`).join("");
    $("#sfxTerrainChoices").innerHTML = terrains.map((item) => `<button type="button" data-sfx-terrain="${item.value}">${item.label}</button>`).join("");
    $("#sfxParamSections").innerHTML = groups.map((group) => `<section class="sfx-param-group"><h3>${group.title}</h3>${group.controls.map(([key, label, hint, min, max]) => `<label class="sfx-slider-row"><span><strong>${label}</strong><small>${hint}</small></span><output data-sfx-value="${key}">${state.params[key].toFixed(2)}</output><input type="range" min="${min}" max="${max}" step="0.01" value="${state.params[key]}" data-sfx-param="${key}" /></label>`).join("")}</section>`).join("");
  }

  window.initSfxLab = function initSfxLab() {
    if (!$("#generateSfx")) return;
    loadHistory();
    renderWorkbench();
    $$("[data-sfx-preset]").forEach((button) => button.addEventListener("click", () => applyPreset(button.dataset.sfxPreset)));
    $$("[data-sfx-engine]").forEach((button) => button.addEventListener("click", () => { state.params = normalize({ ...state.params, engine: button.dataset.sfxEngine }); regenerate(true); }));
    $$("[data-sfx-waveform]").forEach((button) => button.addEventListener("click", () => { state.params = normalize({ ...state.params, waveform: button.dataset.sfxWaveform, engine: "sfxr" }); regenerate(true); }));
    $$("[data-sfx-terrain]").forEach((button) => button.addEventListener("click", () => { state.params = normalize({ ...state.params, footstepTerrain: button.dataset.sfxTerrain, engine: "footsteppr" }); regenerate(true); }));
    $$("[data-sfx-param]").forEach((input) => input.addEventListener("input", () => { state.params = normalize({ ...state.params, [input.dataset.sfxParam]: Number(input.value) }); regenerate(true); }));
    $$("[data-sfx-sample-rate]").forEach((button) => button.addEventListener("click", () => { state.sampleRate = Number(button.dataset.sfxSampleRate); regenerate(true); }));
    $$("[data-sfx-bit-depth]").forEach((button) => button.addEventListener("click", () => { state.bitDepth = Number(button.dataset.sfxBitDepth); regenerate(true); }));
    $$("[data-sfx-export]").forEach((button) => button.addEventListener("click", () => exportAsset(state.assets[state.currentIndex], button.dataset.sfxExport)));
    $("#generateSfx").addEventListener("click", () => {
      const presetId = inferPreset($("#sfxPrompt").value);
      state.presetId = presetId;
      state.params = preset(presetId, state.params);
      regenerate(false);
    });
    $("#sfxIntensity").addEventListener("input", (event) => { state.params = normalize({ ...state.params, masterVolume: Number(event.target.value) / 100 }); regenerate(true); });
    $("#sfxVariations").addEventListener("input", (event) => { $("#sfxVariationsValue").textContent = event.target.value; regenerate(true); });
    $("#playSfx").addEventListener("click", window.playCurrentSfx);
    $("#sendSfxToReaper").addEventListener("click", window.sendSfxToReaperQueue);
    $("#saveSfxHistory").addEventListener("click", saveCurrent);
    $("#exportSfxHistoryZip").addEventListener("click", exportHistoryZip);
    $("#copySfxJson").addEventListener("click", () => { navigator.clipboard?.writeText($("#sfxJsonEditor").value); status("参数 JSON 已复制到剪贴板。"); });
    $("#applySfxJson").addEventListener("click", () => {
      try {
        const parsed = JSON.parse($("#sfxJsonEditor").value);
        state.presetId = presets.some((item) => item.id === parsed.presetId) ? parsed.presetId : null;
        state.sampleRate = sampleRates.includes(Number(parsed.sampleRate)) ? Number(parsed.sampleRate) : state.sampleRate;
        state.bitDepth = bitDepths.includes(Number(parsed.bitDepth)) ? Number(parsed.bitDepth) : state.bitDepth;
        state.params = normalize(parsed.params);
        regenerate(true);
        status("参数 JSON 已应用到工作台。");
      } catch {
        status("JSON 无法解析，请检查格式。");
      }
    });
    state.params = preset("click");
    regenerate(true);
    renderHistory();
    status("已加载完整 SFX 工作台：预设、参数、历史、JSON 与多格式导出均可演示。");
  };

  window.sendSfxToReaperQueue = function sendSfxToReaperQueue() {
    const asset = state.assets[state.currentIndex];
    if (!asset) return;
    setScenario("sfx", { runEffect: true });
    appendMessage("user", `把 ${asset.name}.wav 加入 REAPER 导入队列`);
    appendMessage("agent", `${asset.name}.wav 已进入 import queue。真实客户端会把 WAV 缓存路径传给 reaper.InsertMedia。`);
    $("#demo").scrollIntoView({ behavior: "smooth", block: "start" });
  };
})();

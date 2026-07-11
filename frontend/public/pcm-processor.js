// AudioWorklet processor: captures raw mic audio, resamples it to 16kHz
// mono, converts to 16-bit PCM, and posts the raw bytes back to the main
// thread. This matches the backend's wire-protocol contract (see
// backend/app/core/audio.py) - faster-whisper's native input rate, so no
// resampling is needed server-side.
//
// Runs in the AudioWorklet's own thread (not the main thread), so it can't
// touch the DOM or do anything blocking - it just crunches numbers on each
// 128-sample block Web Audio hands it.

const TARGET_SAMPLE_RATE = 16000;

class PCMProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    // `sampleRate` is a global available inside AudioWorkletGlobalScope -
    // the browser's native mic sample rate (typically 48000).
    this.ratio = sampleRate / TARGET_SAMPLE_RATE;
    this.fractionalIndex = 0;
    this.carry = []; // leftover input samples between process() calls
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || input.length === 0) return true;

    const channelData = input[0]; // mono - just take the first channel
    if (!channelData || channelData.length === 0) return true;

    const samples = this.carry.length ? this.carry.concat(Array.from(channelData)) : Array.from(channelData);

    const outSamples = [];
    let i = this.fractionalIndex;
    while (Math.floor(i) + 1 < samples.length) {
      const idx = Math.floor(i);
      const frac = i - idx;
      // Linear interpolation between two neighboring input samples.
      const sample = samples[idx] * (1 - frac) + samples[idx + 1] * frac;
      outSamples.push(sample);
      i += this.ratio;
    }

    // Keep leftover tail samples for the next process() call so we don't
    // lose audio at block boundaries.
    const consumedUpTo = Math.floor(i);
    this.carry = samples.slice(consumedUpTo);
    this.fractionalIndex = i - consumedUpTo;

    if (outSamples.length > 0) {
      const pcm16 = new Int16Array(outSamples.length);
      for (let j = 0; j < outSamples.length; j++) {
        const s = Math.max(-1, Math.min(1, outSamples[j]));
        pcm16[j] = s < 0 ? s * 0x8000 : s * 0x7fff;
      }
      this.port.postMessage(pcm16.buffer, [pcm16.buffer]);
    }

    return true;
  }
}

registerProcessor("pcm-processor", PCMProcessor);

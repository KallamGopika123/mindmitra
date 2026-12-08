class VoicePcmCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.offset = 0;
    this.pending = [];
  }

  process(inputs, outputs) {
    const channel = inputs[0] && inputs[0][0];
    if (channel) {
      const ratio = sampleRate / 16000;
      while (this.offset < channel.length) {
        this.pending.push(channel[Math.floor(this.offset)]);
        this.offset += ratio;
      }
      this.offset -= channel.length;

      while (this.pending.length >= 320) {
        const pcm = new Int16Array(320);
        for (let i = 0; i < pcm.length; i++) {
          const sample = Math.max(-1, Math.min(1, this.pending[i]));
          pcm[i] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
        }
        this.pending.splice(0, pcm.length);
        this.port.postMessage(pcm.buffer, [pcm.buffer]);
      }
    }
    if (inputs[0] && outputs[0] && outputs[0][0]) outputs[0][0].fill(0);
    return true;
  }
}

registerProcessor('voice-pcm-capture', VoicePcmCapture);

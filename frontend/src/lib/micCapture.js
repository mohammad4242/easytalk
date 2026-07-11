/**
 * Starts capturing mic audio and calls onPcmChunk(ArrayBuffer) for each
 * PCM16 16kHz mono chunk produced by the AudioWorklet processor.
 *
 * Returns a stop() function to release the mic and tear down the audio graph.
 */
export async function startMicCapture(onPcmChunk) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const audioContext = new AudioContext();

  await audioContext.audioWorklet.addModule("/pcm-processor.js");

  const source = audioContext.createMediaStreamSource(stream);
  const workletNode = new AudioWorkletNode(audioContext, "pcm-processor");

  workletNode.port.onmessage = (event) => {
    onPcmChunk(event.data);
  };

  source.connect(workletNode);
  // Not connecting workletNode to audioContext.destination - we don't want
  // to play the mic input back through the speakers (feedback loop).

  function stop() {
    source.disconnect();
    workletNode.disconnect();
    stream.getTracks().forEach((track) => track.stop());
    audioContext.close();
  }

  return stop;
}

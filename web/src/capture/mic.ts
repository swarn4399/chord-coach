// Mic -> AudioWorklet downsampler -> 22.05 kHz chunks (ADR-0003, ADR-0040). The audio
// graph runs at the mic's own rate; the worklet does the resampling itself (ADR-0039).
import workletUrl from './downsampler.worklet.ts?worker&url'

export type MicCapture = {
  /** Releases the mic and closes the audio graph. */
  stop: () => Promise<void>
}

/**
 * Starts capturing; each ~100 ms of 22.05 kHz mono audio is passed to `onChunk`, in an
 * ordinary (not shared) buffer transferred from the worklet.
 */
export async function startMic(
  onChunk: (samples: Float32Array<ArrayBuffer>) => void,
): Promise<MicCapture> {
  // Voice-call processing fades sustained chords and pumps the level, so it's all off.
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
  })
  const context = new AudioContext()
  await context.audioWorklet.addModule(workletUrl)
  // No outputs: nothing is played, and Chrome still runs the node.
  const node = new AudioWorkletNode(context, 'downsampler', { numberOfOutputs: 0 })
  node.port.onmessage = (event: MessageEvent<Float32Array<ArrayBuffer>>) => onChunk(event.data)
  context.createMediaStreamSource(stream).connect(node)

  return {
    stop: async () => {
      for (const track of stream.getTracks()) track.stop()
      await context.close()
    },
  }
}

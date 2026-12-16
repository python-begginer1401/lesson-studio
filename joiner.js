// Assemble independently rendered MP4 scenes while accounting for encoder
// priming and reordered packets. This preserves each scene's A/V alignment.
export async function createJoiner() {
  const m = await import('mediabunny');
  let dir, handle, target;
  const name = `lesson-${Date.now()}.mp4`;
  try {
    dir = await navigator.storage.getDirectory();
    handle = await dir.getFileHandle(name, { create: true });
    target = new m.StreamTarget(await handle.createWritable(), { chunked: true });
  } catch {
    handle = null;
    target = new m.BufferTarget();
  }
  const output = new m.Output({ format: new m.Mp4OutputFormat({ fastStart: false }), target });
  const video = new m.EncodedVideoPacketSource('avc');
  const audio = new m.EncodedAudioPacketSource('aac');
  output.addVideoTrack(video);
  output.addAudioTrack(audio);
  await output.start();
  let bytes = 0, offset = 0, videoSequence = 0, audioSequence = 0;
  return {
    async add(blob) {
      bytes += blob.size;
      if (!handle && bytes > 160 * 1024 * 1024) throw Error('This device lacks writable browser storage for long videos. Use a compatible browser or a shorter lesson.');
      const input = new m.Input({ source: new m.BlobSource(blob), formats: m.ALL_FORMATS });
      try {
        const vt = await input.getPrimaryVideoTrack();
        const at = await input.getPrimaryAudioTrack();
        if (!vt || !at) throw Error('Rendered clip missing video or audio');
        const duration = await input.computeDuration();
        if (!Number.isFinite(duration) || duration <= 0) throw Error('Invalid clip duration');
        const videoPackets = [], audioPackets = [];
        let minTimestamp = 0, maxEnd = duration;
        for (const [track, packets] of [[vt, videoPackets], [at, audioPackets]]) {
          for await (const packet of new m.EncodedPacketSink(track).packets()) {
            if (!Number.isFinite(packet.timestamp) || !Number.isFinite(packet.duration)) throw Error('Invalid packet timing');
            packets.push(packet);
            minTimestamp = Math.min(minTimestamp, packet.timestamp);
            maxEnd = Math.max(maxEnd, packet.timestamp + Math.max(packet.duration, 0));
          }
        }
        if (!videoPackets.length || !audioPackets.length) throw Error('Rendered clip contains no video or audio packets');
        const shift = offset - minTimestamp;
        const audioConfig = await at.getDecoderConfig();
        const videoConfig = await vt.getDecoderConfig();
        for (let i = 0; i < audioPackets.length; i++) {
          await audio.add(audioPackets[i].clone({ timestamp: shift + audioPackets[i].timestamp, sequenceNumber: audioSequence++ }), i === 0 ? { decoderConfig: audioConfig } : undefined);
        }
        for (let i = 0; i < videoPackets.length; i++) {
          await video.add(videoPackets[i].clone({ timestamp: shift + videoPackets[i].timestamp, sequenceNumber: videoSequence++ }), i === 0 ? { decoderConfig: videoConfig } : undefined);
        }
        const span = maxEnd - minTimestamp;
        offset += span;
        return span;
      } finally {
        input.dispose();
      }
    },
    async finish() {
      await output.finalize();
      return handle ? handle.getFile() : new Blob([target.buffer], { type: 'video/mp4' });
    },
    async abort() {
      try { await output.cancel(); } catch {}
      try { await dir?.removeEntry(name); } catch {}
    },
  };
}

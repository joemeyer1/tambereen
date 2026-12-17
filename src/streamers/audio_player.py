import time
from multiprocessing import Queue
from typing import List

import sounddevice as sd

from src.model_managers.model_file_manager import ModelFileManager
from src.time_chunks.TimeChunk import TimeChunk

from src.streamers.streamer_base import StreamerBase


class AudioPlayer(StreamerBase):

    def play_audio_stream(
            self,
            audio_queue: Queue,
            model_dir: str,
            audio_sample_rate: int = 44100,
    ) -> List[TimeChunk]:
        """Reads audio embeddings stream from queue, decodes it to audio, and plays it directly via Python.
        
        This function is typically not used; playing audio directly via Python is slow and sounds glitchy during real-time interaction (though not in recordings). But this method is here for cases where Max MSP patch is not available. Note that novelified audio mixing is only available when streaming to the Max patch, not when playing audio directly in python (which has no mechanism for interactive interpolation).
        """

        audio_movement_projector = ModelFileManager.load_model_back_compat(f"{model_dir}/model")

        time_chunks = []
        while True:
            try:
                if self.run_settings.logging_settings.ENABLE_DEBUG_LOGGING:
                    start_time = time.time_ns()

                time_chunk: TimeChunk = audio_queue.get()
                if time_chunk.audio_chunk.wav_data is None:
                    audio_embeddings = time_chunk.audio_chunk.embedding_frames.transpose(0, 1).expand(1, -1, -1)
                    time_chunk.audio_chunk.wav_data = audio_movement_projector.decode_audio_embs(audio_embeddings.to(next(audio_movement_projector.audio_projector.parameters()).device)).to('cpu')[0].transpose(0,1).numpy()
                    # print(time_chunk.audio_chunk.wav_data.shape, '\n\n\n', time_chunk.audio_chunk.wav_data)
                    sd.play(time_chunk.audio_chunk.wav_data, samplerate=audio_sample_rate)
                time_chunks.append(time_chunk)

                if self.run_settings.logging_settings.ENABLE_DEBUG_LOGGING:
                    end_time = time.time_ns()
                    print(f"play() in {(end_time - start_time) / 1e6} ms\n")

            except KeyboardInterrupt:
                audio_queue.put(time_chunks)
                return time_chunks

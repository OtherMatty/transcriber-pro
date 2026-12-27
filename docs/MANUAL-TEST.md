# Manual test

Use this after the app is installed. First-time Windows install is [SETUP-WINDOWS.md](SETUP-WINDOWS.md). Keep the clip and the transcript on your computer. Do not commit them, and do not paste them into a GitHub issue or pull request.

1. Pick a short clip of your own voice, under one minute. A phone voice memo is fine. Leave it on the Desktop, not inside the project folder.
2. Turn on the virtual environment. On Windows: `.\.venv\Scripts\Activate.ps1`
3. Fast is the default, so this command does not pass `--mode`:

   ```text
   transcriber-pro transcribe C:\Users\YOURNAME\Desktop\test.m4a
   ```

   A text file appears next to the clip. It should say `Mode: Fast (small.en)`. The window should also print the speech device, such as `Speech: CPU, int8.` or `Speech: GPU, float32.` The words should be close to what you said. The window should print progress while it works. `--mode fast` is the same choice. `--device cpu` keeps the run on the CPU. `--precision float32` is full precision on the CPU. `--precision float16` is the faster GPU setting.
4. Quality is optional. This command asks for it:

   ```text
   transcriber-pro transcribe C:\Users\YOURNAME\Desktop\test.m4a --mode quality
   ```

   The new text file should say `Mode: Quality (large-v3-turbo)`. Quality is not recommended for English CPU runs.
5. If you saved a Hugging Face token (setup guide, speaker section), run the same command again and look for `Speaker 1:` lines. If you have no token, the window says speaker labels are off and the text file still has the words.
6. Offline check, after a model has downloaded once:

   ```text
   transcriber-pro transcribe C:\Users\YOURNAME\Desktop\test.m4a --offline
   ```

   You can turn on airplane mode first. The transcript should still be written. The window should not say it is downloading. If it says the model is not on this computer, the first download did not finish. Connect, run once without `--offline`, then try again.
7. Optional: `transcriber-pro capability` prints processors, memory, whether CUDA is available for speech and for speakers, any `config.txt` device or precision override, what `auto` will pick, and a verdict for Fast and Quality (OK, slow, or won't fit), with a rough time for a 5-minute recording. If an NVIDIA GPU is present but `cublas64_12.dll` is missing, the report says the CUDA 12 runtime libraries are missing and `auto` will pick the CPU.
8. Rename a label, after the text file shows `Speaker 1:` lines:

   ```text
   transcriber-pro rename C:\Users\YOURNAME\Desktop\test.txt --name "Speaker 1=Alex"
   ```

   Open the text file again. The Speakers line and the Speaker 1 lines now say Alex. The words are the same. When the file has a second speaker, add `--name "Speaker 2=Jordan"`.

9. Optional, if this computer has an NVIDIA GPU: `transcriber-pro transcribe C:\Users\YOURNAME\Desktop\test.m4a --device gpu`. The window should say speech is using the GPU with `float32`. If PyTorch is the CPU build, speaker recognition should say it is using the CPU, and the words should still be saved. `--precision float16` still runs the faster GPU setting if you ask for it.

Write down how long the default Fast run took, and whether the words and the speaker labels look right. Describe the clip in words (length, file type, what was wrong). Do not attach the clip or the transcript.

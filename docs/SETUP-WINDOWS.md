# Set up Transcriber Pro on Windows 11

This guide is for a person who has not installed Python and has not used a terminal. Follow the steps in order. Do one step, look at the result, then do the next.

Transcriber Pro turns one audio or video file on your computer into a text file. The recording stays on this computer. The app does not upload it. The first run downloads a speech model. After that, you can run with the network off.

**What was checked.** On 14 December 2026 the owner ran this setup on his Windows 11 laptop (HP EliteBook, Intel Core i7-8665U, 4 cores and 8 threads, 32 GB of memory, no NVIDIA graphics card). Install, `transcriber-pro --help`, `transcriber-pro capability`, Fast, and Quality all worked. Python was 3.12.10. PyTorch was the CPU build. ffmpeg was 9.1, the shared build, installed with `winget` as `Gyan.FFmpeg.Shared`. The same install commands were also run on Linux. Steps that the laptop test did not cover are marked **Unverified on Windows.** Fast (`small.en`) is now the default. Quality stays optional.

You need about 10 GB of free disk space. Fast's speech model, the default, is about 484 MB. Quality's is about 1.6 GB, and it downloads only if you ask for `--mode quality`. The speaker-recognition libraries took about 1.6 GB of disk on Linux.

## 1. Install Python 3.12.10

Use this exact version. The big Download button on the python.org homepage may offer a newer Python. This app is built for 3.12. A newer one can fail to install the speaker libraries.

On the laptop that ran the first real test, another Python was already installed. Check before you install.

Open PowerShell (step 2 tells you how, if you have not used it) and type:

```powershell
py --list
```

You will see a list of Python versions. If `3.12` is already there, skip this install and go to step 3. If you see something else, such as 3.14, and you do not see 3.12, install 3.12.10 alongside it. Leave the other Python where it is.

1. Open a web browser.
2. Go to this address. You can copy it and paste it into the address bar:

   `https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe`

3. The browser downloads a file named `python-3.12.10-amd64.exe`. It is about 26 MB. If the browser asks you to keep the file, choose Keep.
4. Open the file. It is usually in your Downloads folder. Double-click it.
5. If Windows asks "Do you want to allow this app to make changes?", choose Yes. **Unverified on Windows.**
6. On the first screen of the installer there are two buttons, **Install Now** and **Customize installation**, and tick boxes underneath. **Unverified on Windows.** The wording of the tick boxes is the wording from the Python 3.12 installer:

   - **Use admin privileges when installing py.exe.** Leave this ticked if you are the administrator of this PC. If Windows will not let you approve the prompt, clear the tick.
   - **Add python.exe to PATH.** If `py --list` already showed a Python, leave this box empty. The `py` launcher is already on the computer, and ticking the box can point `python` at the wrong version. If `py --list` failed because `py` was not recognized, tick this box. It may instead say **Add Python to PATH**.

7. Click **Install Now**. Do not click Customize installation.
8. Wait until it says the setup was successful.
9. If you see a button that says **Disable path length limit**, click it. Model folders have long names. If the button is missing, continue. **Unverified on Windows.**
10. Click Close.
11. Do not install Python from the Microsoft Store. That copy is a different program and it confuses the later steps.

## 2. Open PowerShell

PowerShell is the terminal that comes with Windows. You type one line, press Enter, and the computer answers.

1. Click the Start button.
2. Type `PowerShell`.
3. Click **Windows PowerShell**. Do not click the one that says ISE. Do not click "Run as administrator" unless a later step tells you to. **Unverified on Windows.**
4. A blue or black window opens. The line ends with `>`. That is the prompt. It is waiting for you.

You will paste commands into this window. In Windows 11, Ctrl+V pastes. If that does nothing, right-click inside the window. **Unverified on Windows.**

## 3. Check that Python is the right one

Type this and press Enter:

```powershell
py -3.12 --version
```

You want this answer:

```text
Python 3.12.10
```

If the window says `py is not recognized` or `Python was not found`, close PowerShell, open it again, and try once more. The PATH tick box only takes effect in a new window. If it still fails, go back to step 1 and confirm the **Add python.exe to PATH** box was ticked, then install again.

If the number is 3.13, 3.14, 3.15, or anything other than 3.12.10, `py -3.12` is not the Python you just installed. Run `py --list` again. Install 3.12.10 from the link above if 3.12 is missing, and keep using `py -3.12` in the later steps so the other Python is left alone. The laptop test had another Python installed and still used 3.12.10 this way.

## 4. Get the code

You do not need to install git.

1. In the browser, open the project:

   `https://github.com/OtherMatty/transcriber-pro`

2. If you are testing a pull request, open that pull request and switch to its branch first, so the download is the new code. On the Code page of that branch, the green **Code** button downloads that branch. **Unverified on Windows.**
3. Click the green **Code** button.
4. Click **Download ZIP**.
5. The file is named something like `transcriber-pro-main.zip`.
6. Open File Explorer. Go to Downloads. Right-click the zip file. Click **Extract All**. **Unverified on Windows.**
7. Extract it to a simple folder that is not inside OneDrive. OneDrive can lock files while models download. A good place is:

   `C:\Users\YOURNAME\transcriber-pro-main`

   Replace `YOURNAME` with the name you see under `C:\Users`. The transcript can go in a OneDrive folder later, if you want. The project folder and the model folder should stay local.
8. You should see files inside that folder, including `README.md` and a folder named `transcriber_pro`.

## 5. Go to that folder in PowerShell

1. In File Explorer, open the folder you just extracted.
2. Click the address bar at the top. The path turns into text. Copy it (Ctrl+C).
3. In PowerShell, type `cd` then a space, then a quote, then paste the path, then a quote. Example:

   ```powershell
   cd "C:\Users\YOURNAME\transcriber-pro-main"
   ```

4. Press Enter.
5. The prompt should now show that folder. Type `dir` and press Enter. You should see `README.md` in the list.

If Windows says it cannot find the path, the quotes were left off or the path has a typo. Paste it again.

## 6. Allow the virtual-environment script to run

A virtual environment is a private folder of libraries for this app. Turning it on runs a script. PowerShell blocks scripts until you allow the ones on your own PC.

Type this and press Enter:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

If it asks you to confirm, type `Y` and press Enter.

This does not turn off Windows security. It lets your user account run scripts that were written on this PC. **Unverified on Windows.**

## 7. Create the virtual environment

Type this and press Enter. It can take a minute. Wait until the prompt comes back.

```powershell
py -3.12 -m venv .venv
```

A new folder named `.venv` appears in the project folder. Leave it there. Do not copy it anywhere.

## 8. Turn the virtual environment on

Type this and press Enter:

```powershell
.\.venv\Scripts\Activate.ps1
```

The prompt should now start with `(.venv)`. That means the next commands use this app's Python.

Check it:

```powershell
python --version
```

You want `Python 3.12.10`. If the number is different, the environment is not the one you just made. Close PowerShell, open it, `cd` to the folder again, and run the Activate line again.

Every time you open a new PowerShell window, you must `cd` to the folder and run the Activate line again. The install itself stays.

## 9. Install the app

Stay in the same window, with `(.venv)` showing.

The first install is the math library used for speaker labels. On a laptop with no NVIDIA graphics card, this line asks for the CPU build. It is a large download. Wait until the prompt comes back. It can take several minutes and look still. A laptop with an NVIDIA GPU can keep this CPU build, or install a CUDA build later. Speech can still use the GPU through CTranslate2 when the NVIDIA libraries are present. See the GPU notes after step 10.

```powershell
python -m pip install --upgrade pip
python -m pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cpu
```

Then install Transcriber Pro and the speech engine:

```powershell
python -m pip install -e .
```

Wait for the prompt. If the torch line fails, skip to the common-errors section at the bottom. You can still try speech-to-text with the recovery commands there. Speaker labels need the torch line to succeed.

These two install commands were run on Linux on 13 December 2026. They installed PyTorch 2.15.0+cpu, which reported that CUDA was not available, and pyannote.audio 4.2.0. The speaker libraries used about 1.6 GB of disk. The same commands were not run on Windows. **Unverified on Windows.**

## 10. Check that the command exists

```powershell
transcriber-pro --help
transcriber-pro capability
```

Help lists `transcribe` and `capability`. The capability command prints processors, memory, whether an NVIDIA graphics card is present, whether CUDA is available for speech (CTranslate2) and for speakers (PyTorch), any `device` or `precision` line in `config.txt`, and what `auto` will pick on this computer. Then it prints Fast and Quality, each with a verdict (OK, slow, or won't fit) and a rough time for a 5-minute recording. If you transcribe with Quality and it will not fit, the command stops and suggests Fast. Add `--force` to run it anyway. A slow verdict prints a warning and continues.

### GPU notes (optional)

These notes are for a Windows laptop with an NVIDIA GPU. They were not part of the first laptop test. **Unverified on Windows.**

Leave `--device` off to use `auto`. Speech then uses the GPU when CTranslate2 can see an NVIDIA GPU **and** the CUDA 12 runtime library `cublas64_12.dll` can be loaded, with `float32`. If that precision is not available, it tries `float16`, then `int8_float16`. `--precision float16` still asks for the faster GPU setting. Seeing the GPU driver is not enough: without that runtime library, `capability` says the libraries are missing and `auto` stays on the CPU with `int8`. `--device cpu` keeps speech on the CPU. `--device gpu` stops with a plain error if CUDA or `cublas64_12.dll` is missing.

Speaker recognition uses the GPU only when the installed PyTorch build can see CUDA. The CPU PyTorch line in step 9 is enough for words. If speech is on the GPU and PyTorch is still the CPU build, the window says speaker recognition is using the CPU, and the run continues.

To remember a choice on this machine, open `config.txt` (the same file as the Hugging Face token) and add lines such as:

```text
device = auto
precision = auto
```

A CPU laptop that wants full-precision decoding can use `device = cpu` and `precision = float32`. A GPU laptop that wants the faster `float16` setting can use `precision = float16`. A command such as `--device gpu` wins over the file for that run.

CTranslate2 GPU runs need the NVIDIA CUDA 12 libraries (cuBLAS and cuDNN 9). A system CUDA Toolkit is not required. On Windows the app looks in the virtual environment for pip folders `nvidia\cublas\bin`, `nvidia\cudnn\bin`, and `torch\lib`, and registers those folders before it checks CUDA. You can install the libraries with:

```powershell
python -m pip install nvidia-cublas-cu12 nvidia-cudnn-cu12
```

A CUDA PyTorch build is a separate, larger download from the PyTorch site, and its `torch\lib` folder can also supply those DLLs. Do not replace the CPU install on a laptop that has no NVIDIA card.

If `transcriber-pro` is not recognized, `(.venv)` is missing from the prompt. Run the Activate line from step 8 again. You can also run:

```powershell
python -m transcriber_pro --help
```

## 11. Make a short test clip

Use a recording of your own voice, about 10 to 30 seconds. Do not put it inside the project folder. Do not upload it to GitHub.

**Unverified on Windows.** On Windows 11, the Sound Recorder app is one way:

1. Click Start, type `Sound Recorder`, and open it.
2. Record a sentence. Stop the recording.
3. The file is usually under `Documents\Sound recordings` and ends in `.m4a`.

A voice memo from a phone, copied onto the PC, is also fine. Put the file on the Desktop, for example:

`C:\Users\YOURNAME\Desktop\test.m4a`

## 12. Run the default transcription

Fast uses the smaller English model (`small.en`). It is the default. This command does not say `--mode`. Transcription is English only. There is no `--language` switch.

```powershell
transcriber-pro transcribe "C:\Users\YOURNAME\Desktop\test.m4a"
```

You can also write `--mode fast`. It is the same choice.

Use your real path, inside quotes, because a path with spaces breaks without quotes.

What you should see:

- A line that says the mode is Fast (`small.en`).
- A line that says where speech is running, such as `Speech: CPU, int8.` or `Speech: GPU, float32.`
- On the first run, a download bar. Fast is about 484 MB (measured on Linux: the weights file was 483,545,366 bytes). The Windows folder was not opened on a Windows PC.
- Lines that show how far through the clip the transcription has got, like `Transcribing  00:00:04 / 00:00:20  (20%)`.
- A final line `Saved ...\test.txt`.

Open the text file. It sits next to the recording (`test.txt` on the Desktop). Double-click it. It opens in Notepad. **Unverified on Windows.** The top lines include `Mode: Fast (small.en)`. Under that are time stamps and the words.

Silence is skipped using a small voice-activity file that ships inside the speech engine (about 1 MB). It is not a separate download.

Leave the laptop plugged in. On battery, a long job gets slower. **Unverified on Windows.**

## 13. Run Quality (optional)

Quality is optional. It is not the default, and it is not recommended for English CPU runs. Ask for it with `--mode quality`.

```powershell
transcriber-pro transcribe "C:\Users\YOURNAME\Desktop\test.m4a" --mode quality
```

The first Quality run downloads `large-v3-turbo`, about 1.6 GB. A short clip still has to load that model, which can take a minute before the percentage starts moving. The window prints a line while it loads, and another line if loading goes on.

The text file is overwritten with the Quality transcript. The top line of the body says `Mode: Quality (large-v3-turbo)`.

For a real meeting, Quality on this kind of laptop can take several hours for two hours of audio. The percentage lines are how you tell it is still working. A two-hour file is the wrong first test. Use the short clip first.

To stop a run, click the PowerShell window and press Ctrl+C. The text file is written at the end, so a stopped run does not leave a finished transcript.

## 14. Where the models are, and how big they are

The models are not in the project folder.

On Windows they go here:

`C:\Users\YOURNAME\AppData\Local\TranscriberPro\models`

`AppData` is a hidden folder. **Unverified on Windows.** To see it: open File Explorer, click View, click Show, tick **Hidden items**.

You do not need to open the files inside. Do not delete the folder if you want later runs to work offline. Deleting it means the next run downloads again.

| What | About how big | When it downloads |
| --- | --- | --- |
| Fast speech model, `small.en` (default) | about 484 MB | First default run |
| Quality speech model, `large-v3-turbo` (optional) | about 1.6 GB | First Quality run |
| Speaker model, pyannote community-1 | about 40 MB | First run that has a token |
| Speaker libraries (PyTorch and related) | about 1.6 GB installed | The install in step 9 |

On Linux, with this code, the Fast weights file was 483,545,366 bytes (about 484 MB) and the Quality weights file was 1,617,884,929 bytes (about 1.6 GB). The Windows folder size was not measured on a Windows PC. **Unverified on Windows.**

## 15. Speaker labels (optional)

Without this section, you still get the words. You do not get `Speaker 1:` and `Speaker 2:`.

Speaker recognition uses a free Hugging Face account. You accept the model terms once. The token stays on this PC, outside the project folder. Do not put the token in the project, and do not paste it into GitHub.

### 15.1 Create the account

1. Go to `https://huggingface.co/join`. **Unverified on Windows.**
2. Enter an email and a password. Create the account.
3. Open the email from Hugging Face and confirm the address. The exact wording of that email was not checked for this guide.

### 15.2 Create a token

1. Go to `https://huggingface.co/settings/tokens`. **Unverified on Windows.**
2. Sign in if it asks.
3. Click **Create new token**. The button may say **New token**. **Unverified on Windows.**
4. Name it `transcriber-pro`.
5. Set the type to **Read**. A read token is enough. Do not create a write token for this app.
6. Create it and copy the value. It starts with `hf_`. Hugging Face shows it once. If you lose it, create another and delete the old one on that same page.

### 15.3 Accept the model terms

1. Go to `https://huggingface.co/pyannote/speaker-diarization-community-1`. **Unverified on Windows.**
2. You must be logged into the same account that owns the token.
3. Read the terms. The model is CC-BY-4.0 and access is gated. Accept them. The button is the one Hugging Face shows on a gated model, usually **Agree** or **Agree and access repository**. The exact label was not clicked for this guide. **Unverified on Windows.**
4. The page should then show the model files. If it still says you must agree, the accept did not stick. Try again while logged in.
5. This one page is the page the model card asks you to accept. If a later error names a different `pyannote` page, open that page while logged in and accept it too.

This is for your own computer. Sharing the app with other people is a separate step and is not done yet.

### 15.4 Save the token on this PC

In PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "$env:APPDATA\TranscriberPro"
notepad "$env:APPDATA\TranscriberPro\config.txt"
```

Notepad opens. Type one line. The line must start with `hf_token=`, then your token. Pasting only the token, with no `hf_token=` in front of it, is easy to do and used to be ignored. The app now also accepts a file that is nothing but the token on one line, as long as that line starts with `hf_`. The form below is the one to use. No spaces around the equals sign. No quotes.

```text
hf_token=hf_paste_the_real_token_here
```

The same file can also hold this machine's device and precision, for example `device = auto` and `precision = auto`. Those lines are optional.

Save the file and close Notepad. The folder is:

`C:\Users\YOURNAME\AppData\Roaming\TranscriberPro\config.txt`

That is not the project folder. Do not save the file into the project.

Check the line from PowerShell. This prints `True` when the recommended line is there:

```powershell
Select-String -Path "$env:APPDATA\TranscriberPro\config.txt" -Pattern '^\s*hf_token\s*=\s*hf_' -Quiet
```

If it prints nothing, or `False`, open the file again. The first text on the line should be `hf_token=hf_`.

The token lasts until you delete that file. An environment variable named `HF_TOKEN` is another way, and it wins over the file, but it lasts only for that PowerShell window. The file is the one to use.

### 15.5 Install ffmpeg

Speaker recognition reads audio with ffmpeg. Speech-to-text does not need this step, because its reader brings its own copy. Speaker labels do.

This is the install that worked on the laptop test. It is the shared build, which speaker recognition needs.

```powershell
winget install --id Gyan.FFmpeg.Shared -e --source winget
```

Close PowerShell, open it again, `cd` back to the project, and turn the virtual environment on again (step 8). Then:

```powershell
ffmpeg -version
```

You want a few lines that start with `ffmpeg version`. On the laptop test this was ffmpeg 9.1. If the command is not recognized, close PowerShell, open it again, and try once more so the new Path is picked up. If it is still missing, use the shared zip below. TorchCodec needs the shared libraries (DLL files), not a build that hides them inside one program file. The zip steps were not needed on the laptop test. **Unverified on Windows.**

1. Go to `https://github.com/GyanD/codexffmpeg/releases/latest`. **Unverified on Windows.**
2. Under Assets, download the `.zip` file whose name contains `win64-gpl-shared`. The version number in the name changes. Do not download a file that does not contain `shared`.
3. Right-click the zip, Extract All, to a simple folder such as `C:\Users\YOURNAME\ffmpeg`.
4. Open the folder until you see `ffmpeg.exe` and several `.dll` files in the same `bin` folder.
5. Copy that `bin` folder's address from the File Explorer address bar.
6. Click Start, type `environment variables`, and open **Edit environment variables for your account**. **Unverified on Windows.**
7. Under "User variables", select **Path**, click Edit, click New, and paste the `bin` folder path. Click OK until the windows close.
8. Close PowerShell, open it, and run `ffmpeg -version` again.

### 15.6 Run with speaker labels

Use the same short clip. Two voices are a better test than one, if you have a clip with two people. A one-person clip may show only Speaker 1, which is correct.

```powershell
transcriber-pro transcribe "C:\Users\YOURNAME\Desktop\test.m4a"
```

The window should say it is starting speaker recognition. The text file should contain lines like:

```text
[00:00:01] Speaker 1: Hello.
```

Speaker 1 is whoever speaks first. Speaker 2 is the next new voice. Read the text file so you know which voice is which, then rename the labels:

```powershell
transcriber-pro rename "C:\Users\YOURNAME\Desktop\test.txt" --name "Speaker 1=Alex" --name "Speaker 2=Jordan"
```

That updates `test.txt`. Each Speaker 1 line, and the Speakers line at the top, uses Alex. Words someone said are left as they are. A one-person clip has no Speaker 2, so leave that `--name` off. To write a second file instead of updating this one, add `--out` and a file path, or a folder that already exists. **Unverified on Windows.**

If you want words only, even with a token saved:

```powershell
transcriber-pro transcribe "C:\Users\YOURNAME\Desktop\test.m4a" --no-speakers
```

## 16. Prove the second run is offline

1. Run the default transcription once while you are online, so the model can download (step 12).
2. Turn on airplane mode, or unplug the network. **Unverified on Windows.**
3. Run:

   ```powershell
   transcriber-pro transcribe "C:\Users\YOURNAME\Desktop\test.m4a" --offline
   ```

4. The text file should be written again. The window should not show a download bar. `--offline` tells the app it is not allowed to use the network. If the transcript is still written, the model is already on this computer.
5. Turn the network back on.

If the message says the model is not on this computer, the first download did not finish. Connect, run the same command without `--offline`, wait until it says Saved, then try `--offline` again.

Optional Quality works the same way. After the 1.6 GB model has downloaded once, add `--offline` to a `--mode quality` run too.

## 17. A longer recording

After the short clip looks right, try a longer one. Plug the laptop in. Windows may go to sleep and pause the job. **Unverified on Windows.** Before a long run: Start, Settings, System, Power, and set sleep while plugged in to Never. Set it back when you are done.

Progress lines keep printing. Fast is the default and the shorter wait. A 2-hour meeting on optional Quality can take several hours on this laptop. That estimate is from published benchmarks, not a timing from this PC yet.

The text file lands next to the recording, unless you pass `--out`. To put it in a folder you choose:

```powershell
transcriber-pro transcribe "C:\Users\YOURNAME\Desktop\meeting.m4a" --out "C:\Users\YOURNAME\Documents\Transcripts"
```

The folder must already exist. The file inside it is `meeting.txt`.

## 18. Common errors

**`python` or `py` is not recognized.** The PATH box was not ticked, or PowerShell was already open during the install. Close PowerShell, open it, try `py -3.12 --version`. If it still fails, run the installer again and tick **Add python.exe to PATH**.

**Typing `python` opens the Microsoft Store.** You installed the store alias, or the PATH box was missed. Go to Start, type `Manage app execution aliases`, and turn off the aliases for `python.exe` and `python3.exe`. Then open a new PowerShell and use `py -3.12`. **Unverified on Windows.**

**`running scripts is disabled on this system`.** Do step 6, then the Activate line again.

**`(.venv)` is missing and imports fail.** Run `.\.venv\Scripts\Activate.ps1` in the project folder.

**`No module named faster_whisper` or `No module named transcriber_pro`.** The install in step 9 did not finish, or the virtual environment is off. With `(.venv)` showing, run `python -m pip install -e .` again.

**`unexpected keyword argument 'metadata_errors'`.** The speech library and the audio reader disagree. Update to this version of the app and run the command again. This version works around that mismatch.

**Torch or pyannote fails to install.** Speech-to-text does not need PyTorch. With `(.venv)` showing:

```powershell
python -m pip install "faster-whisper>=1.1.0,<2"
python -m pip install -e . --no-deps
transcriber-pro transcribe "C:\Users\YOURNAME\Desktop\test.m4a" --no-speakers
```

Speaker labels stay off until the torch install succeeds and you install again with `python -m pip install -e .`.

**The window says the settings file does not contain a usable token.** Open `config.txt`. The line should be `hf_token=hf_...`. A file that is only the token, starting with `hf_`, also works. Run the `Select-String` check in step 15.4.

**`--device gpu` says CTranslate2 did not find CUDA.** This computer cannot run speech on the GPU. Use `--device cpu` or `--device auto`. See the GPU notes after step 10.

**`--device gpu` says `cublas64_12.dll` is missing.** An NVIDIA GPU is present, but the CUDA 12 runtime library is not. Use `--device cpu`, or install `nvidia-cublas-cu12` and `nvidia-cudnn-cu12` in the virtual environment. A system CUDA Toolkit is not required. See the GPU notes after step 10.

**`401`, `403`, `gated`, or `access to model is restricted`.** The token is missing, it is from a different account, or the model terms were not accepted. Open `https://huggingface.co/pyannote/speaker-diarization-community-1` while logged in, accept the terms, and check the line in `config.txt`. The words of the transcript are still saved when speaker recognition fails after transcription has finished.

**ffmpeg or torchcodec error during speaker recognition.** Do step 15.5. Speech-to-text can still succeed. The text file keeps the words.

**The file is not found.** Put the path in quotes. Copy it from the File Explorer address bar, then add the file name.

**The download stops part way.** Run the same command again. It continues. You need a few GB free. If the disk is full, free space and run it again.

**The PC runs out of memory.** Close other programs, especially browser windows with many tabs. The default Fast model needs less memory than Quality. If you asked for `--mode quality`, leave that switch off for the next try. This app runs the speech model and speaker recognition one after the other so both models are not loaded together.

**A path is too long.** Click **Disable path length limit** in the Python installer (step 1), or move the project folder closer to `C:\Users\YOURNAME`.

**`You are sending unauthenticated requests to the HF Hub`.** This can appear the first time a speech model downloads. The speech models are public and do not need a token. The warning is about download speed limits. It is not an upload of your recording. You can ignore it. Speaker labels use a token, which also removes this warning.

**The window looks frozen.** Wait for the next progress line. Loading a model can sit for a minute. During a long file, a line repeats every so often even when the percentage does not change, so you can see it is still working.

**Antivirus locks a model file.** Exclude `C:\Users\YOURNAME\AppData\Local\TranscriberPro` from real-time scanning, or wait and run the command again. **Unverified on Windows.**

## 19. What the laptop test covered

On 14 December 2026, on the owner's Windows 11 laptop, these worked: installing with Python 3.12.10, the CPU PyTorch command, `Gyan.FFmpeg.Shared` (ffmpeg 9.1), `transcriber-pro --help`, `transcriber-pro capability`, Fast, and Quality. Fast (`small.en`) is now the default.

These were not part of that test, so treat them as **Unverified on Windows** until someone tries them again:

- The exact words on the Python installer buttons
- PowerShell execution policy and Activate.ps1, if that window has never allowed scripts
- Download ZIP and Extract All
- The Hugging Face sign-up pages and the Agree button
- The manual ffmpeg zip, when winget is not used
- Sound Recorder, sleep settings, and airplane mode
- The four fixes made after that test: m4a speaker audio, cutting a repeated phrase, a label for a short gap, and a new line when the speaker changes

Fast, Quality, and `--offline` were also run on Linux, on a short public-domain clip. See the pull request for that text. Your own clip stays off GitHub.

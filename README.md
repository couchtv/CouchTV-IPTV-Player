# CouchTV Beta 0.0.1

A simple, TV-style IPTV player for Windows that signs in with an Xtream Codes account.

> **CouchTV is a player only.** It includes no channels, movies, playlists or accounts. You need your own login from a provider that is licensed to distribute the content you watch.

## Features

- Xtream Codes login (server URL, username, password), remembered between sessions
- Live TV with groups, search and favorites
- Video preview and full screen
- Now and upcoming program info, plus a timeline guide
- Movies and series
- Catch-up, on channels where your provider archives them
- Recording of the current stream
- Automatic retry in a second stream format if a live channel doesn't start

## Beta status

Live TV and program info have been tried with a real account. Movies, series, the timeline guide, catch-up and recording have **not** been fully tested and may not work with every provider.

## Requirements

- Windows, 64-bit
- [VLC media player](https://www.videolan.org/vlc/), **64-bit**
- An Xtream Codes account
- To run or build from source: [Python 3](https://www.python.org/downloads/)

## Install

### Using the released app

1. Install 64-bit VLC.
2. Download `IPTVPlayer.exe` from the Releases page.
3. Double-click it.

The app is unsigned, so Windows may show "Windows protected your PC". If you trust your download source, choose **More info**, then **Run anyway**.

### Running from source

```
py -m pip install python-vlc
py iptv_player.py
```

### Building the .exe

Put `iptv_player.py` and `build.bat` in one folder and double-click `build.bat`. The app is created at `dist\IPTVPlayer.exe`.

## First run

1. Enter the server URL, for example `http://example.com:8080`.
2. Enter your username and password.
3. Click **Log in**. Later launches log in automatically.

## Controls

Click a channel list entry first so that the keyboard shortcuts apply to it.

| Action | Control |
|---|---|
| Play | Enter or double-click |
| Full screen | Enter or double-click the playing item again |
| Leave full screen | Esc |
| Previous / next channel | Page Up / Page Down (Up / Down in full screen) |
| Skip back / forward 30 seconds | Left / Right in full screen, where the stream allows it |
| Add or remove favorite | F |
| Open the guide | G, or the **Guide** button |
| Start or stop recording | R, or the **Record** button |
| Go back from an episode list | Backspace or Esc |

### Guide and catch-up

The guide shows up to 10 channels, starting at the selected one. Use Left and Right to move through time. Click a current program to watch it. Click a past program marked **↺** to play it from the archive.

### Recording

Recordings are saved to `Videos\CouchTV` in your user folder. Recording opens a second connection to your provider, so it may fail or interrupt playback if your plan allows only one. Scheduled recording isn't available. Only record content you have the right to record.

## Your data and privacy

Your server URL, username, password and favorites are stored in `.iptv_player.json` in your user folder.

**The file is not encrypted.** Don't share it. To sign out or switch accounts, close the app, delete the file and open the app again. This also removes your favorites.

Many providers use `http`, which sends your login without encryption.

## Troubleshooting

| Problem | What to try |
|---|---|
| "VLC needed" message | Install 64-bit VLC. When running from source, also install `python-vlc`. |
| Login fails | Check the server URL, including the port, and your username and password. |
| Black screen | Wait about 20 seconds, try another channel and close other devices using your account. |
| No guide info | Your provider may not supply it for that channel. |

## Reporting bugs

Include your Windows version, what you did and what happened. **Remove your server address, login and stream links** from messages and screenshots.

## Known limitations

- No channel logos or movie posters
- No multi-screen view or scheduled recording
- No in-app sign-out button

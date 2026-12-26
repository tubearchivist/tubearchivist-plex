![](https://i.imgur.com/rCs6taI.jpg)

# TubeArchivist Plex Integration

This is a custom set of Scanner and Agent to integrate [TubeArchivist](https://github.com/tubearchivist/tubearchivist) with Plex.

# Limitations
This is a custom scanner and agent combination. It is expected that you have both the scanner and agent running with Plex in order for it to properly parse the necessary details for pulling in the metadata.

The scanner and agent can only be used to integrate with a single TubeArchivist instance. Additional instance support might have to be built into a future version of the integration.

This pulls a lot of the metadata details directly from TubeArchivist, so TubeArchivist must be running during filesystem scans and metadata refreshes. If it is unable to access TubeArchivist, then it will either attempt to keep what details it currently has or cause exceptions to rise, skipping those files.

This is an early build, so there might be issues with detecting certain feature components. Issues with Feature Requests are recommended to document the request, however we may be unable to fulfill all requests without additional help and support. Pull Requests for features to add functionality or fix issues are welcome.

Playlist integration is an expected roadmap item but is not currently available.

Not all metadata that Plex can show is being provided at this time and will be incorporate with future releases.

# Installation Steps
## Plex Media Server Location
The root `Plex Media Server` directory can be in different locations depending on how it is installed. All references for installation will be based on this location.

Article: [How Do I Manually Install A Plugin?](https://support.plex.tv/articles/201187656-how-do-i-manually-install-a-plugin/)

Article: [How Do I Find the Plug-ins Folder?](https://support.plex.tv/articles/201106098-how-do-i-find-the-plug-ins-folder/)

Article: [Where Is The Plex MediaServer Data Directory Located?](https://support.plex.tv/articles/202915258-where-is-the-plex-media-server-data-directory-located/)

A list of potential default installation locations:

    * '$PLEX_HOME/Library/Application Support/Plex Media Server/',               # Linux
    * '/mnt/user/appdata/plex/Library/Application Support/Plex Media Server',    # Unraid
    * '%LOCALAPPDATA%\Plex Media Server\'                                        # Windows Vista/7/8
    * '%USERPROFILE%\Local Settings\Application Data\Plex Media Server\'         # Windows XP, 2003, Home Server
    * '/volume1/Plex/Library/Application Support/Plex Media Server/',            # Synology, Asustor
    * '/volume1/PlexMediaServer/AppData/Plex Media Server/',                     # Synology [DSM 7.X Update]
    * '/var/lib/plexmediaserver/Library/Application Support/Plex Media Server/', # Debian,Fedora,CentOS,Ubuntu
    * '/usr/local/plexdata/Plex Media Server/',                                  # FreeBSD
    * '/usr/pbi/plexmediaserver-amd64/plexdata/Plex Media Server/',              # TrueNAS
    * '${JAIL_ROOT}/var/db/plexdata/Plex Media Server/',                         # TrueNAS
    * '/c/.plex/Library/Application Support/Plex Media Server/',                 # ReadyNAS
    * '/share/MD0_DATA/.qpkg/PlexMediaServer/Library/Plex Media Server/',        # QNAP
    * '$HOME/Library/Application Support/Plex Media Server/'                     # Mac OS
    * '/raid0/data/module/Plex/sys/Plex Media Server/',                          # Thecus
    * '/raid0/data/PLEX_CONFIG/Plex Media Server/'                               # Thecus Plex community

## First time setup preparations
1. Pull the [API Key](https://docs.tubearchivist.com/api/introduction/#authentication)) for TubeArchivist and have it ready for the configuration files.
2. Ensure that Plex can see the TubeArchivist Media directory that you use to store the downloaded videos.
3. Ensure that the system running Plex can communicate to TubeArchivist.
4. If using a non-standard port (HTTP uses 80, HTTPS uses 443), including the TubeArchivist default port of 8000, that must be included with the `TA_URL` configurations.

## Download `.zip` File
1. Download the Zip File: https://github.com/tubearchivist/tubearchivist-plex/archive/refs/heads/main.zip
2. Unpack the Zip File.
3. Rename the unpacked directory to `TubeArchivist-Agent.bundle`.

## Scanner Installation
> [!NOTE]
> The `Scanners` and `Series` folders are not created by default. If this is your first time using a Scanner, follow the instructions as-is.

1. Inside the `TubeArchivist-Agent.bundle`, move the subdirectory `Scanners` into the `Plex Media Server` directory.
2. Inside the `Scanners\Series` directory, rename or copy the `sample-ta_config.json` to `ta_config.json`.
3. Update the configurations within the `ta_config.json` file to reflect your settings for connecting to the TubeArchivist instance and its [API Key](https://docs.tubearchivist.com/settings/#integrations). Note: If using a non-standard port (HTTP uses 80, HTTPS uses 443), including the TubeArchivist default port of 8000, that must be included with the `TA_URL` configurations.
4. Change the ownership and permissions of both the Python script and configuration JSON file to allow access to the Plex user that is appropriate for your system. This should match most other files already in the `Plex Media Server` directory.
5. After you have placed the Agent, you will restart the Plex Media Server service.

## Agent Installation
1. If there is still a `Scanners` folder in the `TubeArchivist-Agent.bundle` directory, go ahead and move/remove it.
2. Move the `TubeArchivist-Agent.bundle` directory into the `Plex Media Server\Plug-ins` directory.
3. Change the ownership and permissions of the directory and all subdirectories/files to allow access to the Plex user that is appropriate for your system. This should match the other Agent bundles that are already in the `Plex Media Server\Plug-ins` directory.
4. Restart the Plex Media Server service as is appropriate for your system.

## Library Integration
1. After the Scanner and Agent have been installed, create a new (or update an existing) library.
2. Choose the `Manage Library` -> `Edit...` option.
3. On the `General` tab, select the `TV Shows` option.
4. On the `Add Folders` tab, select the TubeArchivist Media location that contains all of the channel folders (the parent folder).
5. On the `Advanced` tab, select or update the following mandatory options:
    * Scanner: `TubeArchivist Scanner`
    * Agent: `TubeArchivist Agent`
    * TubeArchivist API Key: Insert the API Key (this is the same that is used for the Scanner config file)
    * TubeArchivist URL: The URL that Plex can access your TubeArchivist instance. Note: If using a non-standard port (HTTP uses 80, HTTPS uses 443), including the TubeArchivist default port of 8000, that must be included with the `TA_URL` configurations.
6. The Scanner should immediately start finding new videos and update as it sees them, but you can also run a `Scan Library Files` for the Library to initiate a check.
7. The Agent should update the metadata after finding the new videos, but you can also run a `Refresh Metadata` on the Library, Channel, or individual video to initiate an update.

## Optional settings for repeated Plex scans

If you download one video and see Plex go back through the whole channel, start here. Plex decides which files to send to the scanner. You can cut down on how often the scanner asks Tube Archivist about files it’s already seen.

Edit the settings at the top of `TubeArchivist-Agent.bundle/Contents/Libraries/Shared/ta_plex.py` and restart Plex. Leave the file in the agent bundle. The scanner loads it from there too. Check your settings after an upgrade since it can replace the file.

### Try it on one channel

Set `CACHE_SECONDS = 300` and `LOG_REQUESTS = True`. Leave the other settings alone. Download two videos from the same channel within five minutes and check the [scanner log](#log-locations).

Here’s what two consecutive scans looked like when I started with 54 videos and added one at a time.

```text
Scanner cache: 0 hits, 55 lookups, 0 changed, 0 expired
Scanner cache: 55 hits, 1 lookups, 0 changed, 0 expired
```

On the second pass Plex handed the scanner 56 files. It reused 55 results and looked up the one new video. Plex still got all 56 episodes. The scanner also made one ping per scan. If Plex skips an unchanged folder, you won’t see a second scan for it.

A hit requires the same video ID, file size, modification time, ctime and inode. Changed files get a fresh lookup. Failed lookups aren’t cached. If you edit metadata in Tube Archivist without changing the file, the scanner may use the old values until the next scan after expiry. Hits don’t restart the timer and expiry doesn’t schedule a scan.

### If Plex and Tube Archivist run on the same machine

You can skip DNS and the reverse proxy for scanner and agent requests. Set `LOOPBACK_PORT` to the local HTTP port where Plex can reach Tube Archivist at `127.0.0.1`. Keep the usual URL and API key in both configurations. Check the log for `via loopback`.

The plugin sends the API key over local HTTP and keeps the configured Host header. Only use a trusted listener that accepts that header. If Plex runs in its own container, `127.0.0.1` usually points back to that container. Leave the port at `0` if Tube Archivist isn’t reachable there. Loopback rejects redirects and won’t fall back to the configured URL if the connection fails.

### Settings

| Setting | Default | What it does |
| --- | --- | --- |
| `CACHE_SECONDS` | `0` | Set to 1 through 86400 seconds to reuse scanner results. The agent still fetches its own metadata and artwork. |
| `LOOPBACK_PORT` | `0` | Use the configured URL at `0`. Set a local HTTP port to use loopback independently of caching. |
| `LOG_REQUESTS` | `False` | Set to `True` to log request type, route, status, elapsed time, attempt, retry delay and scanner cache counts. |
| `RETRIES` | `0` | Set to `1` or `2` for extra GET attempts on connection errors or HTTP 408, 429, 500, 502, 503 and 504. |
| `TIMEOUT` | `10` | Allow 1 through 60 seconds per socket operation when retries or loopback are enabled. |

Retries back off between attempts. If `Retry-After` exceeds 30 seconds, the plugin stops retrying that request. The extra log lines omit credentials, URLs and video IDs. Existing Plex logs can still include titles and IDs.

To start fresh, clear `Cache/TubeArchivist Scanner` under the Plex data directory between scans. The scanner keeps separate entries by server, credentials, version, route and folder. It skips cache writes larger than 4 MiB per file.

Run `python3 tests/test_scanner.py` from the repository root for the offline tests.

# Troubleshooting
If you are having problems with seeing the Scanner or Agent, confirm that the instructions are followed.
If the Scanner and Agent are selected, but you are not seeing videos, then it could mean that the Scanner is having a problem. Check the Scanner Logs to get more information.

If the Scanner and Agent are selected, but the channels or videos are not pulling in thumbnails, correct titles, or having other issues with the metadata, then it could mean that the Agent is having a problem. Check the Agent Logs to get more information.
Reminder: If using a non-standard port (HTTP uses 80, HTTPS uses 443), including the TubeArchivist default port of 8000, that must be included with the `TA_URL` configurations.

If you have a firewall or Cloudflare proxy, this can block all requests and report back as `HTTP 403: Forbidden`. If you are seeing these, first check that you have the correct `TA_URL`, that the `TA_URL` matches your TubeArchivist `TA_HOST`, then check if your firewall settings. [Issue 32](https://github.com/tubearchivist/tubearchivist-plex/issues/32) has more details for the Cloudflare Firewall and Bot Protection features.

Local subtitles that are provided outside of the TubeArchivist context are not typically supported, but you can still access them via the [Local Media Assets configuration in the Agent Settings for Metadata Agents](https://support.plex.tv/articles/200241558-agents/). Sometimes you will also need to enable the Local Media Assets if subtitles are not showing from TubeArchivist.

# Log Locations
Scanner Log Location: `Plex Media Server/Logs/TubeArchivist Scanner`, default file is `_root_.scanner.log`

Agent Log Location: `Plex Media Server/Logs/PMS Plugin Logs/com.plexapp.agents.tubearchivist_agent.log`

# Issues
If you are still having an issue, either open an Issue in GitHub or a Support Case on the Discord, specifying that it is related to the Plex integration.

# User Scripts/References
This is a list of useful user scripts created by other users like you to extend this project and its functionality. Make sure to check the respective repository links for detailed license information.

Filesystem Monitor/Partial Library Updater Script by @samssausages: [samssausages/plex_scripts](https://github.com/samssausages/plex_scripts/tree/main)

# Special Thanks and Reference
This project is heavily influenced by the works of ZeroQI, JordyAlkema, and BeefTornado, as well as the Plex Media Server's official scanners and agents.

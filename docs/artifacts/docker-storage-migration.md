# Docker storage relocation

The first Waveform image build encountered an exhausted C: drive and Docker storage I/O/read-only errors. The user explicitly requested relocating Docker storage to D:.

- Stopped state was verified before copying the VHDX; no unrelated WSL distributions were unregistered or deleted.
- Copied the 10,959,716,352-byte data disk into `D:\DockerDesktopWSL\disk\docker_data.vhdx`.
- Compared source and destination SHA-256 hashes, then checked the destination again before removing only the verified old source file.
- Backed up Docker settings outside the repository and set `CustomWslDistroDir` to `D:\DockerDesktopWSL`.
- Restarted Docker Desktop and verified that it reports the new path, updates the D: disk, and retains all six pre-existing containers, including the three that resumed running.
- C: free space immediately after relocation was approximately 10.7 GiB. Subsequent builds store Docker image data on D:.

No Docker reset, volume removal, global prune, WSL unregister, or Atlas operation was performed. Detailed local verification and the settings backup are in `D:\DockerDesktopWSL`, outside the source repository. The installed Docker Desktop program remains in its existing location; its large data disk has moved.

Some newly pulled Waveform image layers from the disk-full attempt later failed with executable/bus errors despite correct amd64 metadata. Re-pulling their original tags reused the damaged local snapshots, so the scaffold switched to fresh pinned pgvector/nginx patches and a Redis Debian variant. Only the newly created Waveform Postgres/Redis containers were recreated; their named volumes were retained. Pre-existing project containers remained healthy.

"""Social video upload for Tamtree: a workflow's rendered video, straight to the platform.

Bring-your-own-token by design: each credential type is the user's own
developer app, and Tamtree runs no platform review of its own. Where an
unreviewed app is restricted, the upload lands private, as a draft or in an
inbox, and the node's output says where to finish.

Platforms land one at a time (planning: `changes/2026-09-27-tamshoot-social-share`):

* **YouTube** — `youtube.upload_video` with the `youtube_oauth` credential.
"""

from tamtree_social_publish.credentials import YOUTUBE_CREDENTIAL_TYPE
from tamtree_social_publish.youtube import YouTubeUploadVideoNode

__version__ = "0.1.0"

NODES: list[object] = [YouTubeUploadVideoNode()]

__all__ = ["NODES", "YOUTUBE_CREDENTIAL_TYPE", "YouTubeUploadVideoNode"]

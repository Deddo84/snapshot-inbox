<p align="center"><img src="custom_components/snapshot_inbox/brand/logo@2x.png" alt="Snapshot Inbox" width="420"></p>

# Snapshot Inbox

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Validate](https://github.com/Deddo84/snapshot-inbox/actions/workflows/validate.yml/badge.svg)](https://github.com/Deddo84/snapshot-inbox/actions/workflows/validate.yml)

Camera and doorbell snapshots for your Home Assistant notifications, done properly.

Every notification keeps **its own** photo. Tapping it opens **that exact photo** full screen in the Home Assistant app, with pinch‑to‑zoom, and you can swipe to older or newer ones, save the ones that matter and delete the rest. Old photos are cleaned up automatically.

- **Private by design.** Photos are stored in your local media folder and shown through Home Assistant's own signed links. Nothing is exposed through `/local` (`www`), nothing leaves your network.
- **No YAML setup.** Add a camera from *Settings → Devices & services*. Cleanup rules are editable from the integration options.
- **Works with any camera entity.** Doorbells, IP cameras, Frigate, Reolink, generic cameras.
- **Android and iOS.** The capture action returns everything a notification needs for both apps.
- **Nothing left behind.** Removing a camera deletes its unsaved photos. Saved photos are kept until you delete them.

## Requirements

- Home Assistant **2026.3** or newer.
- The default `local` media folder (present on Home Assistant OS and Supervised; on Container it is the folder mounted on `/media`).
- The Home Assistant Companion app on your phone.

## Installation

### HACS (custom repository)

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/Deddo84/snapshot-inbox`, type **Integration**.
2. Download **Snapshot Inbox** and restart Home Assistant.
3. *Settings → Devices & services → Add integration → Snapshot Inbox* and pick your camera. Repeat for more cameras.

### Manual

Copy `custom_components/snapshot_inbox` into your `config/custom_components` folder and restart.

## Usage

Call `snapshot_inbox.capture` with a response variable and use its result in the notification:

```yaml
actions:
  - action: snapshot_inbox.capture
    data:
      config_entry_id: YOUR_ENTRY_ID   # pick the camera in the UI editor
    response_variable: snap
  - action: notify.mobile_app_your_phone
    data:
      title: Front door
      message: Someone is at the door.
      data:
        image: "{{ snap.image }}"          # Android + iOS thumbnail
        clickAction: "{{ snap.url }}"      # Android: tap opens the viewer
        url: "{{ snap.url }}"              # iOS: tap opens the viewer
        attachment:                        # iOS rich attachment
          url: "{{ snap.image }}"
          content-type: jpeg
```

The action returns:

| Key        | Description                                                  |
|------------|--------------------------------------------------------------|
| `image`    | Authenticated path of the photo, for the notification image. |
| `url`      | Viewer link of this exact photo, for the tap action.         |
| `file`     | File name of the photo.                                      |
| `camera`   | Camera entity used.                                          |
| `taken_at` | Capture time (ISO 8601).                                     |

### Deleting a snapshot from an automation

`snapshot_inbox.delete` removes one snapshot. Useful when you capture first and decide later whether to notify:

```yaml
  - action: snapshot_inbox.capture
    data:
      config_entry_id: YOUR_ENTRY_ID
    response_variable: snap
  - delay: 10
  - if:
      - condition: state
        entity_id: binary_sensor.front_door_person
        state: "off"
    then:
      - action: snapshot_inbox.delete
        data:
          config_entry_id: YOUR_ENTRY_ID
          file: "{{ snap.file }}"
      - stop: Nobody at the door
```

### The viewer

- Pinch, double‑tap or mouse wheel to zoom; drag to move around.
- Swipe or use the arrows to go to newer / older photos.
- **Save** keeps a photo forever (it is moved to a `saved` folder that cleanup never touches). Tap again to release it.
- **Delete** asks for a second tap, then removes the photo.

The viewer is a hidden page of Home Assistant: it is not in the sidebar and opens only from a link.

### Cleanup

Per camera, in the integration options:

- **Keep for** (default 7 days)
- **Maximum snapshots** (default 50)

Cleanup runs after each capture and every hour. Saved photos are never removed.

## Where the files are

`<media>/snapshot_inbox/<entry id>/` for recent photos and `<media>/snapshot_inbox/<entry id>/saved/` for saved ones. You can also browse them in *Media → My media*.

## Privacy and security

- Photos are only reachable by logged‑in Home Assistant users (the media folder requires authentication; the viewer uses short‑lived signed links).
- Any logged‑in user can view, save and delete photos in the viewer.
- No cloud service, no external requests.

## License

MIT

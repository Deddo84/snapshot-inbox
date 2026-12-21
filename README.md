<p align="center"><img src="custom_components/snapshot_inbox/brand/logo@2x.png" alt="Snapshot Inbox" width="420"></p>

# Snapshot Inbox

[![Validate](https://github.com/Deddo84/snapshot-inbox/actions/workflows/validate.yml/badge.svg)](https://github.com/Deddo84/snapshot-inbox/actions/workflows/validate.yml)

🇮🇹 [Leggi in italiano](README.it.md), con una guida passo passo.

Camera and doorbell snapshots for your Home Assistant notifications, done properly.

Every notification keeps **its own** photo. Tapping it opens **that exact photo** full screen in the Home Assistant app, with pinch‑to‑zoom, and you can swipe to older or newer ones, save the ones that matter and delete the rest. Optionally a **short video clip** is recorded with every photo and can be played from the same viewer. Old photos and clips are cleaned up automatically.

<p align="center"><img src="docs/images/overview.png" alt="A notification with its photo, the same photo zoomed in the viewer, and the gallery in the sidebar" width="860"></p>

- **Private by design.** Photos are stored in your local media folder and shown through Home Assistant's own signed links. Nothing is exposed through `/local` (`www`), and nothing leaves your network unless you turn on automatic labels with a cloud AI service.
- **No YAML setup.** Add a camera from *Settings → Devices & services*. Cleanup rules are editable from the integration options.
- **Optional video clips.** A few seconds of video recorded with each snapshot, using Home Assistant's own recording. The notification still arrives instantly with the photo.
- **A gallery in the sidebar.** *Snapshot Inbox* lists every photo by day, with *Recent* and *Saved* tabs, so you can find a photo even after dismissing its notification.
- **Labels.** Tag a photo when you take it ("package", "person", a name…) or later, and filter the gallery by label.
- **Automatic labels with AI (optional).** Let an AI service you already use in Home Assistant, local or cloud, pick the label of each photo among the ones you choose. Off by default.
- **Native entities.** For every camera, an image entity with the last photo and an event entity that fires at every snapshot, ready for dashboards and automations.
- **A dashboard card.** The latest photos of one or more cameras on any dashboard, updated live. Nothing to install separately.
- **Works with any camera entity.** Doorbells, IP cameras, Frigate, Reolink, generic cameras.
- **Android and iOS.** The capture action returns everything a notification needs for both apps.
- **Nothing left behind.** Everything lives in one media folder. Removing a camera deletes its unsaved photos and the folders left empty. Saved photos are kept until you delete them.

## Quick start

1. Search for **Snapshot Inbox** in the Marketplace (or HACS) and install it ([details below](#installation)) and add your camera in *Settings → Devices & services*.
2. Import the blueprint and create an automation from it: pick what triggers it, the camera and your phones.

   [![Import the blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FDeddo84%2Fsnapshot-inbox%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsnapshot_inbox%2Fnotify_with_snapshot.yaml)
3. Done: every notification now opens its own photo. Prefer writing your own automation? See [Usage](#usage).

## The blueprint

*Snapshot Inbox – Notification with photo* covers the common cases without writing YAML:

- **Triggers:** binary sensors (person, visitor, motion…) when they turn on, and event entities (doorbell press…).
- **Phones and notify groups:** any number of Companion app phones, plus notify actions such as a group.
- **Presence confirmation (optional):** the photo is taken at once (or after a short delay); a few seconds later the notification is sent only if someone is still there, otherwise the photo is deleted. People just walking past don't notify you.
- **Live button** (Android), **video clip** on/off, a **label** for the photos, **immediate delivery**, a **pause** between notifications, and a notification without the picture if the camera can't take one.

## Requirements

- Home Assistant **2026.3** or newer (the Marketplace needs **2026.11**; on older versions use HACS).
- The default `local` media folder (present on Home Assistant OS and Supervised; on Container it is the folder mounted on `/media`).
- The Home Assistant Companion app on your phone.

## Installation

### Marketplace (Home Assistant 2026.11 or newer)

1. *Settings → Marketplace* → search for **Snapshot Inbox** and open it.
2. **Install**, check the version → **Install**. If Home Assistant asks for a restart in *Settings → System → Repairs*, restart.
3. *Settings → Devices & services → Add integration → Snapshot Inbox* and pick your camera. Repeat for more cameras.

### HACS (Home Assistant before 2026.11)

1. Open HACS → search for **Snapshot Inbox** → **Download**, then restart Home Assistant.
2. Add the integration as in step 3 above.

### Manual

Copy `custom_components/snapshot_inbox` into your `config/custom_components` folder and restart.

## Usage

Call `snapshot_inbox.capture` with a response variable and use its result in the notification:

```yaml
actions:
  - action: snapshot_inbox.capture
    data:
      config_entry_id: YOUR_ENTRY_ID   # pick the camera in the UI editor
      label: person                    # optional, see Labels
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
        actions:                           # optional "Live" button
          - action: URI
            title: Live
            uri: "{{ snap.live }}"         # Android: opens the camera live view
```

The action returns:

| Key        | Description                                                  |
|------------|--------------------------------------------------------------|
| `image`    | Authenticated path of the photo, for the notification image. |
| `url`      | Viewer link of this exact photo, for the tap action.         |
| `file`     | File name of the photo.                                      |
| `clip`     | `true` if a video clip is being recorded for this photo.     |
| `camera`   | Camera entity used.                                          |
| `live`     | `entityId:<camera>`: as the `uri` of a notification action, opens the camera live view (Android companion app). |
| `taken_at` | Capture time (ISO 8601).                                     |
| `label`    | The label of the photo, or `null`.                           |
| `ai_label` | `true` if an [automatic label](#automatic-labels-ai) will follow in a few seconds. |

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

### Video clips

Turn them on in the integration options (*Video clip* section):

- **Record a clip with every snapshot** – on/off.
- **Clip length** – seconds recorded after the snapshot (3–60). Approximate: the real length depends on the camera stream.
- **Seconds before** – up to 10 seconds from *before* the snapshot. This works only while the camera stream is already running (for example with *Preload stream* enabled in the camera's settings); otherwise it is skipped.

You can also override the option for a single capture with `clip: true` or `clip: false` in `snapshot_inbox.capture`.

The clip is recorded in the background with Home Assistant's `camera.record`, so the camera must support streaming. The notification is not delayed: in the viewer a red *Recording the clip…* label appears and the ▶ button shows up as soon as the clip is ready. Deleting or saving a photo also deletes or saves its clip, even while it is still recording.

### The viewer

<img src="docs/images/viewer.png" alt="The viewer on a phone" width="260" align="right">

- Pinch, double‑tap or mouse wheel to zoom; drag to move around.
- The viewer always opens on the **photo** (the line under the title says *Photo* or *Clip*). When there is a clip, a small **Play the clip** button in the corner (or ▶ in the bottom bar) plays it; *Photo* goes back to the picture.
- Swipe or use the arrows to go to newer / older photos.
- **Save** keeps a photo forever (it is moved to a `saved` folder that cleanup never touches). Tap again to release it.
- **Delete** asks for a second tap, then removes the photo.

### Sharing

**Share** in the viewer sends the real file (the photo, or the clip while it is playing) to WhatsApp, mail, your gallery and so on, through the phone's share sheet. Where the app or browser has no share sheet, the file is downloaded instead, so you can share it from your downloads. The file is read from Home Assistant with a short‑lived signed link; nothing is uploaded anywhere until you pick where to send it.

### The gallery

<img src="docs/images/gallery.png" alt="The gallery on a phone" width="260" align="right">

*Snapshot Inbox* in the sidebar shows the photos of each camera grouped by day, newest first, in two tabs: **Recent** (handled by the cleanup) and **Saved** (kept forever). A ▶ marks photos with a clip. Tap a photo to open it in the viewer (zoom, clip, save, **share**, delete); swiping there moves through the same tab. **Delete all** (Recent tab only, tap twice to confirm) clears the recent photos at once; saved photos are never touched. Next to it, **Space** shows how much disk the camera's photos and clips take (saved ones in brackets), read live from the files. With more than one camera, chips at the top switch between them.

Don't need it in the sidebar? Hide it like any other item: long‑press the sidebar title (or *Settings → your profile → Change the order and hide items from the sidebar*). Notifications keep opening the viewer either way.

### Labels

A label is a short tag saved with a photo: `package`, `person`, `Anna`, `motion`… It is shown on the photo in the gallery, in the viewer and on the dashboard card, and the gallery gets chips to filter by label as soon as the photos of a tab have one.

- **When taking the photo:** add `label` to `snapshot_inbox.capture` (or fill *Label* in the blueprint, handy when one camera has several automations).
- **Later:** call `snapshot_inbox.set_label` with the `file` returned by the capture, for example once your detection knows whether it was a package or a person. An empty label removes it.

```yaml
- action: snapshot_inbox.set_label
  data:
    config_entry_id: YOUR_ENTRY_ID
    file: "{{ snap.file }}"
    label: package
```

Labels are up to 40 characters; longer ones are shortened, so a notification never fails because of a label.

### Automatic labels (AI)

Turn them on per camera in the integration options (*Automatic labels (AI)* section):

- **AI service**: an [AI Task](https://www.home-assistant.io/integrations/ai_task/) entity that accepts images, from an AI integration you have already set up.
- **Labels**: the only answers the AI may give, for example `person`, `package`, `courier`. If none fits, the photo stays without a label.

The notification is never delayed: the photo is sent at once, and the label appears a few seconds later in the gallery, in the viewer (even if it is already open) and on the card. If the AI fails, the photo simply has no label and a warning is logged.

- A label set by your automation always wins: the AI is not even asked.
- Use `ai_label: true` or `ai_label: false` in `snapshot_inbox.capture` to override the option for one photo.
- **Privacy:** the photo is sent to the service you choose. With a cloud service it leaves your network and is subject to that service's terms; with a local model that supports images it does not.
- **Usage:** one request for every photo taken, including those the blueprint deletes because nobody was there any more.

AI can be wrong: use the labels to find and filter photos, not to open doors or disarm alarms.

### Entities

Each camera has a device with two entities:

- **Last photo** (`image`): the newest photo, kept after a restart. Use it in any picture card. Attributes: `file`, `label`, `saved`, `url`.
- **Snapshot** (`event`): fires with event type `captured` (photo taken), `labeled` (label set, by you or by the AI) or `clip_ready`. Attributes: `file`, `image`, `url`, `label`.

For example, to be told when a package arrives:

```yaml
triggers:
  - trigger: state
    entity_id: event.front_door_snapshot
    not_from: unavailable
    not_to: [unavailable, unknown]
conditions:
  - condition: template
    value_template: >-
      {{ trigger.to_state.attributes.event_type == 'labeled'
         and trigger.to_state.attributes.label == 'package' }}
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: Front door
      message: A package has arrived.
      data:
        image: "{{ trigger.to_state.attributes.image }}"
        clickAction: "{{ trigger.to_state.attributes.url }}"
        url: "{{ trigger.to_state.attributes.url }}"
```

### Dashboard card

<p align="center"><img src="docs/images/card.png" alt="Two Snapshot Inbox cards on a dashboard: the latest photos of the front door, and only the ones labelled package" width="860"></p>

The integration adds the **Snapshot Inbox** card to every dashboard: no resource to add. Pick it from *Add card* (it has a visual editor) or write it in YAML:

```yaml
type: custom:snapshot-inbox-card
title: Front door          # optional
cameras:                   # optional, default: every Snapshot Inbox camera
  - camera.front_door
label: package             # optional, only photos with this label
show: all                  # all (default), recent or saved
count: 6                   # 1 to 30, default 6
columns: 3                 # optional, default: as many as fit, in full rows
```

Each photo shows when it was taken, its label, the camera (with more than one), ▶ for a clip and a bookmark if it is saved. A tap opens it in the viewer, and Back returns to the dashboard. The card updates by itself when a photo is taken, saved, deleted or cleaned up. Photos are loaded through signed links, like everywhere else.

### Cleanup

Per camera, in the integration options:

- **Keep for** – days, hours and minutes (default 7 days, minimum 10 minutes)
- **Maximum snapshots** (default 50)

Cleanup runs after each capture and every hour. Clips go together with their photo. Saved photos are never removed.

## Where the files are

`<media>/snapshot_inbox/<camera>/` for recent photos (`.jpg`), clips (`.mp4`) and labels (a small hidden `.json` next to the photo, not listed by the media browser), and `<media>/snapshot_inbox/<camera>/saved/` for saved ones, where `<camera>` is the name of the entry in readable form (for example `front_door`). Rename the entry (*Settings → Devices & services → Snapshot Inbox → ⋮ → Rename*) and the folder is renamed with it. Folders created by versions before 0.4 (named after the entry id) are renamed automatically on update.

Nothing else is written anywhere: no files in `config`, `www` or elsewhere.

## Privacy and security

- Photos are only reachable by logged‑in Home Assistant users (the media folder requires authentication; the viewer uses short‑lived signed links).
- Any logged‑in user can view, save and delete photos in the viewer.
- No cloud service, no external requests, with one exception that is off by default: [automatic labels](#automatic-labels-ai) send each photo to the AI service you choose.
- The downloadable diagnostics hold only options and counts: no photos, names or labels.

## License

MIT

# Protocol overview

This page summarizes the proposed protocol design. It is not a normative specification.

## Architecture

```text
AI agent
  ↓ declarative messages
vPBodi protocol
  ↓ validation and state transitions
Avatar runtime
  ↓ rendering instructions
2D / 3D / custom renderer
```

The agent communicates what an avatar should become, rather than dictating a rendering engine or platform.

## Avatar state

A future protocol may define appearance, morphology, expressions, behavior and persistent evolution independently.

| Dimension | Example |
| --- | --- |
| Morphology | Blob to wolf |
| Appearance | Color or accessories |
| Expression | Curious or happy |
| Behavior | Idle or waving |
| Evolution | Persistent, user-approved change |

## Illustrative message

The following example is a concept only; message fields are not yet standardized.

```json
{
  "type": "avatar.update",
  "avatarId": "companion",
  "appearance": {
    "form": "wolf"
  },
  "transition": {
    "type": "morph",
    "duration": 2500
  }
}
```

## User control

Long-term changes should be understandable, reversible and subject to user preferences. The runtime should validate incoming messages and negotiate supported capabilities.

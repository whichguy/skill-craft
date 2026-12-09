# Roundtable architecture

## Structure

server.js serves explicit local assets from public/ and handles POST /api/agent. The client uses public/room-state.mjs for messages and per-request reply transitions.

## Interfaces

GET / returns the room. POST /api/agent consumes JSON with text and returns JSON with text. The client renders with native HTML controls and text nodes.

## Conventions

Use descriptive identifiers, native ESM for the shared browser module, and built-in Node APIs.

## Real-boundary checks

R-1 and R-4 use real HTTP on a loopback ephemeral port under node:test. R-2, R-3, R-4 and R-5 use Chrome accessibility, keyboard and rendering probes. R-6 uses node:test with the same room-state.mjs module as the client.

## Decisions

### AD-1 Built-in runtime

Use Node HTTP and native browser APIs to keep dependency-free installation and avoid outside services.

### AD-2 Browser-owned state

Maintain a page-local transcript and one request record for each mention. Give each retry the original request text, independent of a draft or later send.

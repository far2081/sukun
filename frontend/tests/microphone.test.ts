import assert from "node:assert/strict";
import test from "node:test";
import {
  acquireMicrophoneStream,
  classifyMicrophoneError,
  runMicrophoneDiagnostic,
} from "../src/hooks/microphone.ts";

function makeFakeTrack(readyState = "live") {
  let stopped = false;
  return {
    kind: "audio",
    get readyState() {
      return stopped ? "ended" : readyState;
    },
    stop() {
      stopped = true;
    },
    get wasStopped() {
      return stopped;
    },
  };
}

function makeFakeStream(tracks) {
  return {
    getAudioTracks: () => tracks,
    getTracks: () => tracks,
  };
}

test("acquireMicrophoneStream requests permission before enumerating devices and verifies live track", async () => {
  const callOrder = [];
  const track = makeFakeTrack("live");
  const stream = makeFakeStream([track]);

  const result = await acquireMicrophoneStream({
    isSecureContext: true,
    hasMediaRecorder: true,
    mediaDevices: {
      async getUserMedia(constraints) {
        assert.deepEqual(constraints, { audio: true });
        callOrder.push("getUserMedia");
        return stream;
      },
      async enumerateDevices() {
        callOrder.push("enumerateDevices");
        return [
          { kind: "videoinput", deviceId: "cam-1", label: "Camera", groupId: "g1", toJSON: () => ({}) },
          { kind: "audioinput", deviceId: "mic-1", label: "Built-in Mic", groupId: "g2", toJSON: () => ({}) },
        ];
      },
    },
  });

  assert.deepEqual(callOrder, ["getUserMedia", "enumerateDevices"]);
  assert.equal(result.track.readyState, "live");
  assert.equal(result.audioInputs.length, 1);
  assert.equal(result.audioInputs[0].deviceId, "mic-1");
});

test("acquireMicrophoneStream waits for delayed permission before enumerating devices", async () => {
  const callOrder = [];
  const track = makeFakeTrack("live");
  const stream = makeFakeStream([track]);

  const result = await acquireMicrophoneStream({
    isSecureContext: true,
    hasMediaRecorder: true,
    mediaDevices: {
      async getUserMedia() {
        await new Promise((resolve) => setTimeout(resolve, 25));
        callOrder.push("getUserMedia_resolved");
        return stream;
      },
      async enumerateDevices() {
        callOrder.push("enumerateDevices");
        return [
          { kind: "audioinput", deviceId: "mic-delayed", label: "USB Mic", groupId: "g1", toJSON: () => ({}) },
        ];
      },
    },
  });

  assert.deepEqual(callOrder, ["getUserMedia_resolved", "enumerateDevices"]);
  assert.equal(result.audioInputs.length, 1);
});

test("classifyMicrophoneError distinguishes NotAllowedError, NotFoundError, NotReadableError, OverconstrainedError, SecurityError", () => {
  const denied = classifyMicrophoneError(Object.assign(new Error("denied"), { name: "NotAllowedError" }));
  assert.equal(denied.code, "NotAllowedError");
  assert.match(denied.message, /permission was denied/i);
  assert.doesNotMatch(denied.message, /no microphone device was found/i);

  const notFound = classifyMicrophoneError(Object.assign(new Error("none"), { name: "NotFoundError" }));
  assert.equal(notFound.code, "NotFoundError");
  assert.match(notFound.message, /no microphone device was found/i);

  const busy = classifyMicrophoneError(Object.assign(new Error("busy"), { name: "NotReadableError" }));
  assert.equal(busy.code, "NotReadableError");
  assert.match(busy.message, /busy or unavailable/i);
  assert.doesNotMatch(busy.message, /no microphone device was found/i);

  const overconstrained = classifyMicrophoneError(
    Object.assign(new Error("bad constraints"), { name: "OverconstrainedError" })
  );
  assert.equal(overconstrained.code, "OverconstrainedError");
  assert.match(overconstrained.message, /audio settings|constraints/i);

  const security = classifyMicrophoneError(Object.assign(new Error("insecure"), { name: "SecurityError" }));
  assert.equal(security.code, "SecurityError");
  assert.match(security.message, /security settings|HTTPS/i);
});

test("acquireMicrophoneStream rejects ended track as NotReadableError and stops tracks", async () => {
  const endedTrack = makeFakeTrack("ended");
  const stream = makeFakeStream([endedTrack]);

  await assert.rejects(
    () =>
      acquireMicrophoneStream({
        isSecureContext: true,
        hasMediaRecorder: true,
        mediaDevices: {
          async getUserMedia() {
            return stream;
          },
          async enumerateDevices() {
            return [];
          },
        },
      }),
    (err) => err instanceof Error && err.name === "NotReadableError"
  );
  assert.equal(endedTrack.wasStopped, true);
});

test("acquireMicrophoneStream rejects empty audio track list as NotFoundError", async () => {
  const stream = makeFakeStream([]);

  await assert.rejects(
    () =>
      acquireMicrophoneStream({
        isSecureContext: true,
        hasMediaRecorder: true,
        mediaDevices: {
          async getUserMedia() {
            return stream;
          },
        },
      }),
    (err) => err instanceof Error && err.name === "NotFoundError"
  );
});

test("acquireMicrophoneStream rejects insecure context with SecurityError", async () => {
  await assert.rejects(
    () =>
      acquireMicrophoneStream({
        isSecureContext: false,
        hasMediaRecorder: true,
        mediaDevices: {
          async getUserMedia() {
            throw new Error("should not be called");
          },
        },
      }),
    (err) => err instanceof Error && err.name === "SecurityError"
  );
});

test("runMicrophoneDiagnostic returns privacy-safe track/device info and stops the stream", async () => {
  const track = Object.assign(makeFakeTrack("live"), { enabled: true, muted: false });
  const stream = makeFakeStream([track]);

  const diag = await runMicrophoneDiagnostic({
    isSecureContext: true,
    permissionsQuery: async () => ({ state: "granted" }),
    mediaDevices: {
      async getUserMedia() {
        return stream;
      },
      async enumerateDevices() {
        return [
          {
            kind: "audioinput",
            deviceId: "secret-device-id",
            label: "Secret Realtek Mic Label",
            groupId: "g1",
            toJSON: () => ({}),
          },
        ];
      },
    },
  });

  assert.equal(diag.isSecureContext, true);
  assert.equal(diag.hasMediaDevices, true);
  assert.equal(diag.hasGetUserMedia, true);
  assert.equal(diag.hasEnumerateDevices, true);
  assert.equal(diag.permissionState, "granted");
  assert.equal(diag.audioInputCount, 1);
  assert.deepEqual(diag.trackState, { readyState: "live", enabled: true, muted: false });
  assert.equal(diag.errorName, null);
  assert.equal(diag.errorCategory, "none");
  assert.equal(diag.stage, "complete");
  assert.equal(track.wasStopped, true);
  const serialized = JSON.stringify(diag);
  assert.equal(serialized.includes("Secret Realtek Mic Label"), false);
  assert.equal(serialized.includes("secret-device-id"), false);
});

test("runMicrophoneDiagnostic preserves exact original getUserMedia error", async () => {
  const diag = await runMicrophoneDiagnostic({
    isSecureContext: true,
    permissionsQuery: async () => ({ state: "prompt" }),
    mediaDevices: {
      async getUserMedia() {
        throw Object.assign(new Error("hardware busy"), { name: "NotReadableError" });
      },
      async enumerateDevices() {
        return [];
      },
    },
  });

  assert.equal(diag.stage, "getUserMedia");
  assert.equal(diag.errorName, "NotReadableError");
  assert.equal(diag.errorCategory, "NotReadableError");
  assert.equal(diag.permissionState, "prompt");
  assert.equal(diag.audioInputCount, null);
});

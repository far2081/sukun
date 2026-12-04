import assert from "node:assert/strict";
import test from "node:test";
import {
  acquireMicrophoneStream,
  classifyMicrophoneError,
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

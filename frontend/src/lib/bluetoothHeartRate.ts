"use client";

import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Live Bluetooth LE heart-rate monitor.
 *
 * Uses the standard BLE Heart Rate Service (0x180D) and Heart Rate Measurement
 * characteristic (0x2A37), which is implemented by chest straps (Polar, Wahoo,
 * Garmin HRM), many sport watches in "broadcast heart rate" mode, and other
 * consumer BLE devices. No vendor account or API key is required.
 */

export type LiveStatus =
  | "unsupported"
  | "idle"
  | "connecting"
  | "connected"
  | "disconnected"
  | "error";

export interface HeartRatePoint {
  t: number;
  bpm: number;
}

export interface LiveTrackerState {
  status: LiveStatus;
  deviceName: string | null;
  heartRate: number | null;
  hrvSdnn: number | null;
  rmssd: number | null;
  sensorContact: boolean | null;
  battery: number | null;
  samples: HeartRatePoint[];
  lastUpdated: number | null;
  connectedAt: number | null;
  error: string | null;
}

export interface LiveSummary {
  heart_rate: number | null;
  hrv_sdnn: number | null;
  device_name: string | null;
  sample_count: number;
}

const EMPTY_STATE: LiveTrackerState = {
  status: "idle",
  deviceName: null,
  heartRate: null,
  hrvSdnn: null,
  rmssd: null,
  sensorContact: null,
  battery: null,
  samples: [],
  lastUpdated: null,
  connectedAt: null,
  error: null,
};

const MAX_SAMPLES = 300; // ~5 minutes at one notification per second
const RR_WINDOW_MS = 5 * 60 * 1000;
const HRV_WINDOW_BEATS = 60;

export interface ParsedHeartRate {
  bpm: number;
  sensorContact: boolean | null;
  rrIntervals: number[];
}

/**
 * Parse a Heart Rate Measurement packet per the Bluetooth GATT specification.
 * Exported so the bit-level parsing can be unit-tested without a device.
 */
export function parseHeartRateMeasurement(value: DataView): ParsedHeartRate | null {
  if (value.byteLength < 2) return null;

  const flags = value.getUint8(0);
  const is16Bit = (flags & 0x01) !== 0;
  let offset = 1;

  if (offset + (is16Bit ? 2 : 1) > value.byteLength) return null;
  const bpm = is16Bit ? value.getUint16(offset, true) : value.getUint8(offset);
  offset += is16Bit ? 2 : 1;

  const contactSupported = (flags & 0x04) !== 0;
  const contactDetected = (flags & 0x02) !== 0;
  const sensorContact = contactSupported ? contactDetected : null;

  // Energy Expended (uint16, kJ) is present before RR intervals.
  if (flags & 0x08) offset += 2;

  const rrIntervals: number[] = [];
  if (flags & 0x10) {
    while (offset + 1 < value.byteLength) {
      const raw = value.getUint16(offset, true);
      offset += 2;
      const rrMs = (raw / 1024) * 1000;
      // Reject implausible beats (30–200 BPM) from motion artefacts.
      if (rrMs >= 300 && rrMs <= 2000) rrIntervals.push(rrMs);
    }
  }

  if (bpm < 20 || bpm > 250) return null;
  return { bpm, sensorContact, rrIntervals };
}

export function computeHrv(rrIntervals: number[]): {
  sdnn: number | null;
  rmssd: number | null;
} {
  const recent = rrIntervals.slice(-HRV_WINDOW_BEATS);
  if (recent.length < 2) return { sdnn: null, rmssd: null };

  const mean = recent.reduce((sum, rr) => sum + rr, 0) / recent.length;
  const variance =
    recent.reduce((sum, rr) => sum + (rr - mean) ** 2, 0) / recent.length;

  let diffSquares = 0;
  for (let i = 1; i < recent.length; i += 1) {
    diffSquares += (recent[i] - recent[i - 1]) ** 2;
  }

  return {
    sdnn: Math.sqrt(variance),
    rmssd: Math.sqrt(diffSquares / (recent.length - 1)),
  };
}

function bluetoothUnavailableMessage(): string {
  if (typeof window !== "undefined" && !window.isSecureContext) {
    return "Live Bluetooth needs a secure page. Open the app at http://localhost:3000 or over HTTPS.";
  }
  return "This browser does not support Web Bluetooth. Use Chrome or Edge on desktop or Android (Safari and Firefox do not support it).";
}

export function useHeartRateMonitor() {
  // null until the client has checked; avoids a server/client hydration
  // mismatch because navigator is unavailable during server rendering.
  const [supported, setSupported] = useState<boolean | null>(null);
  const [state, setState] = useState<LiveTrackerState>({ ...EMPTY_STATE });

  const stateRef = useRef(state);
  const deviceRef = useRef<BluetoothDevice | null>(null);
  const characteristicRef = useRef<BluetoothRemoteGATTCharacteristic | null>(null);
  const rrRef = useRef<Array<{ t: number; rr: number }>>([]);
  const samplesRef = useRef<HeartRatePoint[]>([]);

  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  useEffect(() => {
    const isSupported =
      typeof navigator !== "undefined" && !!navigator.bluetooth;
    setSupported(isSupported);
    if (!isSupported) {
      setState((prev) =>
        prev.status === "idle" ? { ...prev, status: "unsupported" } : prev
      );
    }
  }, []);

  const onMeasurement = useCallback((event: Event) => {
    const characteristic = event.target as BluetoothRemoteGATTCharacteristic;
    if (!characteristic.value) return;

    const parsed = parseHeartRateMeasurement(characteristic.value);
    if (!parsed) return;

    const now = Date.now();
    if (parsed.rrIntervals.length > 0) {
      rrRef.current = [
        ...rrRef.current,
        ...parsed.rrIntervals.map((rr) => ({ t: now, rr })),
      ].filter((entry) => now - entry.t <= RR_WINDOW_MS);
    }

    const hrv = computeHrv(rrRef.current.map((entry) => entry.rr));
    samplesRef.current = [
      ...samplesRef.current,
      { t: now, bpm: parsed.bpm },
    ].slice(-MAX_SAMPLES);

    setState((prev) => ({
      ...prev,
      status: "connected",
      heartRate: parsed.bpm,
      hrvSdnn: hrv.sdnn,
      rmssd: hrv.rmssd,
      sensorContact: parsed.sensorContact,
      samples: samplesRef.current,
      lastUpdated: now,
      error: null,
    }));
  }, []);

  const handleDisconnected = useCallback(() => {
    characteristicRef.current = null;
    setState((prev) =>
      prev.status === "idle" || prev.status === "unsupported"
        ? prev
        : { ...prev, status: "disconnected", sensorContact: null }
    );
  }, []);

  const readBattery = useCallback(async (server: BluetoothRemoteGATTServer) => {
    try {
      const service = await server.getPrimaryService("battery_service");
      const characteristic = await service.getCharacteristic("battery_level");
      const value = await characteristic.readValue();
      if (value.byteLength >= 1) {
        setState((prev) => ({ ...prev, battery: value.getUint8(0) }));
      }
    } catch {
      // Battery service is optional on many heart-rate devices.
    }
  }, []);

  const attachToDevice = useCallback(
    async (device: BluetoothDevice) => {
      if (!device.gatt) {
        throw new Error("This device does not expose a Bluetooth GATT server.");
      }

      const server = await device.gatt.connect();
      try {
        const service = await server.getPrimaryService("heart_rate");
        const characteristic = await service.getCharacteristic(
          "heart_rate_measurement"
        );
        await characteristic.startNotifications();

        characteristic.addEventListener(
          "characteristicvaluechanged",
          onMeasurement
        );
        characteristicRef.current = characteristic;
        deviceRef.current = device;

        // Re-adding the same listener is a no-op in the DOM, so this is safe
        // when reconnecting to a device that was already attached.
        device.addEventListener("gattserverdisconnected", handleDisconnected);

        rrRef.current = [];
        samplesRef.current = [];

        setState((prev) => ({
          ...prev,
          status: "connected",
          deviceName: device.name?.trim() || "Bluetooth heart-rate device",
          heartRate: null,
          hrvSdnn: null,
          rmssd: null,
          sensorContact: null,
          battery: null,
          samples: [],
          lastUpdated: null,
          connectedAt: Date.now(),
          error: null,
        }));

        void readBattery(server);
      } catch (error) {
        // Do not leave a half-open GATT connection behind when the device
        // lacks the expected heart-rate service.
        try {
          server.disconnect();
        } catch {
          // Ignore teardown errors.
        }
        throw error;
      }
    },
    [handleDisconnected, onMeasurement, readBattery]
  );

  const connect = useCallback(async () => {
    if (typeof navigator === "undefined" || !navigator.bluetooth) {
      setState((prev) => ({
        ...prev,
        status: "unsupported",
        error: bluetoothUnavailableMessage(),
      }));
      return;
    }

    setState((prev) => ({
      ...prev,
      status: "connecting",
      error: null,
    }));

    // First try the device from the previous session; this avoids showing the
    // chooser again after a brief dropout.
    const previous = deviceRef.current;
    if (previous && !previous.gatt?.connected) {
      try {
        await attachToDevice(previous);
        return;
      } catch {
        try {
          previous.gatt?.disconnect();
        } catch {
          // Ignore a device that already dropped.
        }
        deviceRef.current = null;
        characteristicRef.current = null;
      }
    }

    try {
      const device = await navigator.bluetooth.requestDevice({
        filters: [{ services: ["heart_rate"] }],
        optionalServices: ["battery_service", "device_information"],
      });
      await attachToDevice(device);
    } catch (error: any) {
      const cancelled =
        error?.name === "NotFoundError" || error?.name === "AbortError";
      setState((prev) => ({
        ...prev,
        status: cancelled ? "idle" : "error",
        error: cancelled
          ? null
          : error?.message ||
            "Could not connect to the device. Make sure it is awake and in range.",
      }));
    }
  }, [attachToDevice]);

  const disconnect = useCallback(() => {
    const device = deviceRef.current;
    const characteristic = characteristicRef.current;

    try {
      void characteristic?.stopNotifications().catch(() => undefined);
    } catch {
      // The characteristic may already be invalid after a dropout.
    }
    try {
      device?.gatt?.disconnect();
    } catch {
      // Ignore a device that has already disconnected.
    }
    device?.removeEventListener("gattserverdisconnected", handleDisconnected);

    deviceRef.current = null;
    characteristicRef.current = null;
    rrRef.current = [];
    samplesRef.current = [];

    setState((prev) => ({
      ...prev,
      status:
        typeof navigator !== "undefined" && navigator.bluetooth
          ? "disconnected"
          : "unsupported",
      deviceName: null,
      heartRate: null,
      hrvSdnn: null,
      rmssd: null,
      sensorContact: null,
      battery: null,
      samples: [],
      lastUpdated: null,
      connectedAt: null,
    }));
  }, [handleDisconnected]);

  /** Average HR and HRV over the most recent window, for persistence. */
  const getSummary = useCallback((): LiveSummary => {
    const now = Date.now();
    const recent = samplesRef.current.filter((sample) => now - sample.t <= 60_000);
    const averageHeartRate =
      recent.length > 0
        ? recent.reduce((sum, sample) => sum + sample.bpm, 0) / recent.length
        : stateRef.current.heartRate;

    const hrv = computeHrv(rrRef.current.map((entry) => entry.rr));

    return {
      heart_rate:
        averageHeartRate === null ? null : Math.round(averageHeartRate),
      hrv_sdnn:
        hrv.sdnn === null ? null : Math.round(hrv.sdnn * 10) / 10,
      device_name: stateRef.current.deviceName,
      sample_count: recent.length,
    };
  }, []);

  useEffect(() => {
    return () => {
      try {
        void characteristicRef.current?.stopNotifications().catch(() => undefined);
      } catch {
        // Ignore teardown errors.
      }
      try {
        deviceRef.current?.gatt?.disconnect();
      } catch {
        // Ignore teardown errors.
      }
      deviceRef.current?.removeEventListener(
        "gattserverdisconnected",
        handleDisconnected
      );
    };
  }, [handleDisconnected]);

  return {
    state,
    supported,
    connect,
    disconnect,
    getSummary,
  };
}

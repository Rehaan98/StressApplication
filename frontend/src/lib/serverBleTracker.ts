"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  api,
  API_BASE_URL,
  BleDevice,
  BleStatus,
  session,
} from "@/lib/api";
import type {
  LiveSummary,
  LiveTrackerState,
} from "@/lib/bluetoothHeartRate";

const WS_URL = `${API_BASE_URL.replace(/^http/, "ws")}/tracker/ble/stream`;
const MAX_SAMPLES = 300;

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

function stateFromStatus(data: BleStatus): LiveTrackerState {
  return {
    status: data.connected ? "connected" : "disconnected",
    deviceName: data.device_name ?? null,
    heartRate: data.heart_rate ?? null,
    hrvSdnn: data.hrv_sdnn ?? null,
    rmssd: data.rmssd ?? null,
    sensorContact: data.sensor_contact ?? null,
    battery: data.battery ?? null,
    samples: data.samples ?? [],
    lastUpdated: data.last_updated ? Date.parse(data.last_updated) : null,
    connectedAt: data.connected_at ? Date.parse(data.connected_at) : null,
    error: data.error ?? null,
  };
}

/**
 * Server-side Bluetooth bridge.
 *
 * The backend connects to the tracker through the host's Bluetooth stack and
 * streams readings over a WebSocket, so this works in Safari and other
 * browsers without Web Bluetooth support.
 */
export function useServerBleTracker() {
  const [state, setState] = useState<LiveTrackerState>({ ...EMPTY_STATE });
  const [available, setAvailable] = useState<boolean | null>(null);
  const [canControl, setCanControl] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [devices, setDevices] = useState<BleDevice[]>([]);
  const [scanHint, setScanHint] = useState<string | null>(null);
  const [scanError, setScanError] = useState("");

  const stateRef = useRef(state);
  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  const applyStatus = useCallback((data: BleStatus) => {
    setAvailable(data.available);
    setCanControl(data.can_control !== false);
    setState(stateFromStatus(data));
  }, []);

  const refresh = useCallback(async () => {
    try {
      const status = await api.bleStatus();
      applyStatus(status);
    } catch (error: any) {
      setState((prev) => ({
        ...prev,
        status: "error",
        error:
          error.response?.data?.detail ||
          error.message ||
          "Could not reach the Bluetooth bridge.",
      }));
    }
  }, [applyStatus]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  // Open one WebSocket whenever the server reports a live connection. The
  // socket reconnects with backoff if it drops while the device stays connected.
  useEffect(() => {
    if (state.status !== "connected") return;

    let disposed = false;
    let socket: WebSocket | null = null;
    let retryTimer: number | undefined;
    let retryDelay = 1500;

    const open = () => {
      if (disposed) return;
      const token = session.getAccessToken();
      if (!token) return;

      socket = new WebSocket(WS_URL);
      socket.onopen = () => {
        retryDelay = 1500;
        socket?.send(JSON.stringify({ type: "auth", token }));
      };

      socket.onmessage = (event) => {
        let message: any;
        try {
          message = JSON.parse(event.data);
        } catch {
          return;
        }

        if (message.type === "status") {
          applyStatus(message as BleStatus);
        } else if (message.type === "reading") {
          const recordedAt = message.recorded_at
            ? Date.parse(message.recorded_at)
            : Date.now();
          setState((prev) => ({
            ...prev,
            status: "connected",
            heartRate:
              typeof message.heart_rate === "number"
                ? message.heart_rate
                : prev.heartRate,
            hrvSdnn:
              typeof message.hrv_sdnn === "number"
                ? message.hrv_sdnn
                : prev.hrvSdnn,
            rmssd:
              typeof message.rmssd === "number" ? message.rmssd : prev.rmssd,
            sensorContact:
              typeof message.sensor_contact === "boolean"
                ? message.sensor_contact
                : prev.sensorContact,
            battery:
              typeof message.battery === "number"
                ? message.battery
                : prev.battery,
            samples: message.sample
              ? [...prev.samples, message.sample].slice(-MAX_SAMPLES)
              : prev.samples,
            lastUpdated: recordedAt,
            error: null,
          }));
        } else if (message.type === "disconnected") {
          setState((prev) => ({
            ...prev,
            status: "disconnected",
            sensorContact: null,
            error: message.reason || "The Bluetooth device disconnected.",
          }));
        }
      };

      socket.onerror = () => {
        socket?.close();
      };

      socket.onclose = (event) => {
        socket = null;
        if (disposed) return;
        if (event.code === 1008) {
          setState((prev) => ({
            ...prev,
            error: "Live stream authentication failed. Sign in again.",
          }));
          return;
        }
        retryTimer = window.setTimeout(open, retryDelay);
        retryDelay = Math.min(retryDelay * 2, 10000);
      };
    };

    open();

    return () => {
      disposed = true;
      if (retryTimer) window.clearTimeout(retryTimer);
      socket?.close();
    };
  }, [state.status, applyStatus]);

  const scan = useCallback(async () => {
    setScanning(true);
    setScanError('');
    setScanHint(null);
    try {
      const result = await api.bleScan(8);
      setDevices(result.devices || []);
      setScanHint(result.hint ?? null);
    } catch (error: any) {
      setScanError(
        error.response?.data?.detail ||
          error.message ||
          "Could not scan for Bluetooth devices."
      );
    } finally {
      setScanning(false);
    }
  }, []);

  const connect = useCallback(
    async (address: string) => {
      setState((prev) => ({
        ...prev,
        status: "connecting",
        error: null,
      }));
      setScanError('');
      try {
        const status = await api.bleConnect(address);
        applyStatus(status);
      } catch (error: any) {
        setState((prev) => ({
          ...prev,
          status: "error",
          error:
            error.response?.data?.detail ||
            error.message ||
            "Could not connect to the Bluetooth device.",
        }));
      }
    },
    [applyStatus]
  );

  const disconnect = useCallback(async () => {
    try {
      const status = await api.bleDisconnect();
      applyStatus(status);
      setState({ ...EMPTY_STATE, status: "disconnected" });
    } catch (error: any) {
      setState((prev) => ({
        ...prev,
        error:
          error.response?.data?.detail ||
          error.message ||
          "Could not disconnect the Bluetooth device.",
      }));
    }
  }, [applyStatus]);

  const getSummary = useCallback((): LiveSummary => {
    const current = stateRef.current;
    const now = Date.now();
    const recent = current.samples.filter((sample) => now - sample.t <= 60_000);
    const averageHeartRate =
      recent.length > 0
        ? recent.reduce((sum, sample) => sum + sample.bpm, 0) / recent.length
        : current.heartRate;

    return {
      heart_rate:
        averageHeartRate === null ? null : Math.round(averageHeartRate),
      hrv_sdnn:
        current.hrvSdnn === null
          ? null
          : Math.round(current.hrvSdnn * 10) / 10,
      device_name: current.deviceName,
      sample_count: recent.length,
    };
  }, []);

  return {
    state,
    available,
    canControl,
    scanning,
    devices,
    scanHint,
    scanError,
    scan,
    connect,
    disconnect,
    getSummary,
    refresh,
  };
}

/**
 * Minimal Web Bluetooth typings.
 *
 * TypeScript's DOM lib does not include Web Bluetooth, and the app only needs
 * the small subset used by the live heart-rate monitor. Keeping the declarations
 * local avoids an extra dependency.
 */

interface BluetoothDevice extends EventTarget {
  readonly id: string;
  readonly name?: string;
  readonly gatt?: BluetoothRemoteGATTServer;
  addEventListener(
    type: 'gattserverdisconnected',
    listener: (event: Event) => void
  ): void;
  removeEventListener(
    type: 'gattserverdisconnected',
    listener: (event: Event) => void
  ): void;
}

interface BluetoothRemoteGATTServer {
  readonly device: BluetoothDevice;
  readonly connected: boolean;
  connect(): Promise<BluetoothRemoteGATTServer>;
  disconnect(): void;
  getPrimaryService(
    service: string | number
  ): Promise<BluetoothRemoteGATTService>;
}

interface BluetoothRemoteGATTService {
  readonly device: BluetoothDevice;
  readonly uuid: string;
  getCharacteristic(
    characteristic: string | number
  ): Promise<BluetoothRemoteGATTCharacteristic>;
}

interface BluetoothRemoteGATTCharacteristic extends EventTarget {
  readonly value?: DataView;
  startNotifications(): Promise<BluetoothRemoteGATTCharacteristic>;
  stopNotifications(): Promise<BluetoothRemoteGATTCharacteristic>;
  readValue(): Promise<DataView>;
  addEventListener(
    type: 'characteristicvaluechanged',
    listener: (event: Event) => void
  ): void;
  removeEventListener(
    type: 'characteristicvaluechanged',
    listener: (event: Event) => void
  ): void;
}

interface BluetoothRequestDeviceOptions {
  filters?: Array<{
    services: Array<string | number>;
    name?: string;
    namePrefix?: string;
  }>;
  acceptAllDevices?: boolean;
  optionalServices?: Array<string | number>;
}

interface Bluetooth {
  requestDevice(
    options: BluetoothRequestDeviceOptions
  ): Promise<BluetoothDevice>;
  getDevices?(): Promise<BluetoothDevice[]>;
}

interface Navigator {
  readonly bluetooth?: Bluetooth;
}

#!/usr/bin/env python3
"""
Interactive Hardware Test Script for space plant grow system.
Allows controlling individual relay channels (PCF8574 at 0x27)
and servo channels (PCA9685 at 0x40) individually from the terminal.

Usage:
    source venv/bin/activate
    python3 sensor_tests/interactive_test.py
"""

import sys
import time

try:
    import board
    import busio
    from adafruit_pcf8574 import PCF8574
    from adafruit_pca9685 import PCA9685
    from adafruit_motor import servo
except ImportError as e:
    print("ERROR: Missing required libraries!")
    print("Please ensure your virtual environment is active and dependencies are installed:")
    print("  source venv/bin/activate")
    print("  pip install -r requirements.txt")
    print(f"Original error: {e}")
    sys.exit(1)

# I2C Addresses
RELAY_ADDRESS = 0x27
PCA_ADDRESS = 0x40


def print_menu() -> None:
    print("\n" + "=" * 50)
    print("        INTERACTIVE HARDWARE CONTROLLER")
    print("=" * 50)
    print("  [R] - Control a Relay (PCF8574)")
    print("  [S] - Control a Servo (PCA9685)")
    print("  [P] - Control a Peltier PWM (PCA9685)")
    print("  [A] - Read ADS1115 Analog Voltages")
    print("  [Q] - Quit")
    print("=" * 50)


def main() -> None:
    # Initialize I2C
    try:
        i2c = busio.I2C(board.SCL, board.SDA)
    except Exception as e:
        print(f"CRITICAL: Failed to initialize I2C bus: {e}")
        return

    # Initialize Relay Board
    pcf = None
    try:
        pcf = PCF8574(i2c, address=RELAY_ADDRESS)
        relay_pins = [pcf.get_pin(n) for n in range(8)]
        # Set all relays to high (OFF for active-low boards)
        for pin in relay_pins:
            pin.switch_to_output(value=True)
        print(f"✓ PCF8574 Relay Expanders detected at address 0x{RELAY_ADDRESS:02X}")
    except Exception as e:
        print(f"⚠ PCF8574 Relay Expander NOT initialized: {e}")
        relay_pins = []

    # Initialize PCA9685 PWM/Servo
    pca = None
    try:
        pca = PCA9685(i2c, address=PCA_ADDRESS)
        pca.frequency = 50  # 50Hz suitable for servos
        print(f"✓ PCA9685 PWM Expander detected at address 0x{PCA_ADDRESS:02X}")
    except Exception as e:
        print(f"⚠ PCA9685 PWM Expander NOT initialized: {e}")

    # Track active servos to prevent re-initializing
    active_servos = {}

    while True:
        print_menu()
        choice = input("Enter choice (R/S/P/A/Q): ").strip().upper()

        if choice == "Q":
            print("\nResetting all outputs and exiting...")
            # Release all relays (turn off)
            for pin in relay_pins:
                pin.value = True
            # Set all PCA9685 channels to 0 duty cycle
            if pca:
                for i in range(16):
                    pca.channels[i].duty_cycle = 0
                pca.deinit()
            print("Done. Goodbye!")
            break

        elif choice == "R":
            if not pcf:
                print("Relay board not available.")
                continue
            try:
                ch_str = input("Enter relay channel (0-7, or 'all'): ").strip().lower()
                state_str = input("Enter state (1 for ON, 0 for OFF): ").strip()
                state = state_str == "1"

                # Active-low relay: False logic state turns the relay ON (closes switch)
                relay_value = not state

                if ch_str == "all":
                    for idx, pin in enumerate(relay_pins):
                        pin.value = relay_value
                    print(f"All relays set to {'ON' if state else 'OFF'}")
                else:
                    ch = int(ch_str)
                    if 0 <= ch <= 7:
                        relay_pins[ch].value = relay_value
                        print(f"Relay P{ch} set to {'ON' if state else 'OFF'}")
                    else:
                        print("Invalid channel number. Must be 0 to 7.")
            except ValueError:
                print("Invalid input format.")
            except Exception as e:
                print(f"Relay action failed: {e}")

        elif choice == "S":
            if not pca:
                print("PCA9685 board not available.")
                continue
            try:
                ch = int(input("Enter PCA9685 Servo channel (0-15): ").strip())
                if not (0 <= ch <= 15):
                    print("Channel must be between 0 and 15.")
                    continue

                angle_str = input("Enter servo angle (0 to 180, or 'off' to disable): ").strip().lower()
                if angle_str == "off":
                    pca.channels[ch].duty_cycle = 0
                    if ch in active_servos:
                        del active_servos[ch]
                    print(f"Servo channel {ch} pulse disabled.")
                else:
                    angle = float(angle_str)
                    if not (0 <= angle <= 180):
                        print("Angle must be between 0 and 180 degrees.")
                        continue
                    
                    if ch not in active_servos:
                        active_servos[ch] = servo.Servo(pca.channels[ch], min_pulse=500, max_pulse=2500)
                    
                    print(f"Setting servo channel {ch} to {angle}°")
                    active_servos[ch].angle = angle
            except ValueError:
                print("Invalid input format.")
            except Exception as e:
                print(f"Servo action failed: {e}")

        elif choice == "P":
            if not pca:
                print("PCA9685 board not available.")
                continue
            try:
                ch = int(input("Enter PCA9685 PWM channel (0-15): ").strip())
                if not (0 <= ch <= 15):
                    print("Channel must be between 0 and 15.")
                    continue

                duty = float(input("Enter duty cycle percentage (0 to 100): ").strip())
                if not (0.0 <= duty <= 100.0):
                    print("Duty cycle must be between 0 and 100%.")
                    continue

                # 16-bit register value
                val_16bit = int((duty / 100.0) * 65535)
                pca.channels[ch].duty_cycle = val_16bit
                print(f"PWM channel {ch} set to {duty}% duty cycle (0x{val_16bit:04X})")
            except ValueError:
                print("Invalid input format.")
            except Exception as e:
                print(f"PWM action failed: {e}")

        elif choice == "A":
            # Attempt to read ADS1115 voltages
            print("\nScanning ADS1115 analog channels (3 samples averaged)...")
            from adafruit_ads1x15.analog_in import AnalogIn
            import adafruit_ads1x15.ads1115 as ADS
            
            for addr in (0x48, 0x49):
                try:
                    ads_chip = ADS.ADS1115(i2c, address=addr)
                    print(f"\nBoard 0x{addr:02X}:")
                    for channel in range(4):
                        chan = AnalogIn(ads_chip, channel)
                        # Average 3 samples
                        voltages = [chan.voltage for _ in range(3)]
                        avg_voltage = sum(voltages) / len(voltages)
                        print(f"  Channel {channel}: {avg_voltage:.4f} V")
                        time.sleep(0.05)
                except Exception as e:
                    print(f"Board 0x{addr:02X} not responding or error: {e}")

        else:
            print("Invalid option. Enter R, S, P, A, or Q.")


if __name__ == "__main__":
    main()

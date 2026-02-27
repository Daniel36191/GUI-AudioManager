#!/usr/bin/env python3
import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk
import subprocess
import json
import re
import threading
import time
from typing import Dict, List, Optional
import pasimple

class PipeWireController:
    def __init__(self):
        self.sinks = {}
        self.sources = {}
        self.target_sinks = []  # Your sink
        self.target_sources = ["General-Volume", "Spotify-Volume", "Mic-Output", "Discord-Volume"]  # Your sources
        self.load_devices()
    
    def run_wpctl_command(self, command: List[str]) -> str:
        """Run a wpctl command and return output"""
        try:
            result = subprocess.run(["wpctl"] + command, capture_output=True, text=True, check=True)
            return result.stdout
        except subprocess.CalledProcessError as e:
            print(f"Error running wpctl command {command}: {e}")
            return ""
    
    def run_pactl_command(self, command: List[str]) -> str:
        """Run a pactl command and return output"""
        try:
            result = subprocess.run(["pactl"] + command, capture_output=True, text=True, check=True)
            return result.stdout
        except subprocess.CalledProcessError as e:
            print(f"Error running pactl command {command}: {e}")
            return ""
    
    def load_devices(self):
        """Load specific audio sinks and sources from PipeWire with exact matching"""
        self.sinks = {}
        self.sources = {}
        
        print("Loading your specific audio devices with exact matching...")
        
        # Clear and reload using a more precise method
        self.load_devices_with_pactl()
        
        # Debug output
        print(f"Final sinks: {list(self.sinks.keys())}")
        print(f"Final sources: {list(self.sources.keys())}")
    
    def load_devices_with_pactl(self):
        """Load devices using pactl with better identification"""
        # Load sinks
        try:
            result = subprocess.run(["pactl", "list", "sinks", "short"], capture_output=True, text=True, check=True)
            for line in result.stdout.strip().split('\n'):
                if line.strip():
                    parts = line.split('\t')
                    if len(parts) >= 2:
                        sink_name = parts[1]
                        if sink_name in self.target_sinks:
                            self.sinks[sink_name] = {
                                'name': sink_name,
                                'id': parts[0],
                                'volume': 1.0,
                                'mute': False,
                                'description': parts[2] if len(parts) > 2 else sink_name,
                                'type': 'sink',
                                'found': True
                            }
                            print(f"Found sink: {sink_name} (ID: {parts[0]})")
        except subprocess.CalledProcessError as e:
            print(f"Error getting sinks: {e}")
        
        # Load sources
        try:
            result = subprocess.run(["pactl", "list", "sources", "short"], capture_output=True, text=True, check=True)
            for line in result.stdout.strip().split('\n'):
                if line.strip():
                    parts = line.split('\t')
                    if len(parts) >= 2:
                        source_name = parts[1]
                        if source_name in self.target_sources:
                            self.sources[source_name] = {
                                'name': source_name,
                                'id': parts[0],
                                'volume': 1.0,
                                'mute': False,
                                'description': parts[2] if len(parts) > 2 else source_name,
                                'type': 'source',
                                'found': True
                            }
                            print(f"Found source: {source_name} (ID: {parts[0]})")
        except subprocess.CalledProcessError as e:
            print(f"Error getting sources: {e}")
        
        # Create placeholders for not found devices
        for sink_name in self.target_sinks:
            if sink_name not in self.sinks:
                print(f"Warning: Sink {sink_name} not found")
                self.sinks[sink_name] = {
                    'name': sink_name,
                    'id': None,
                    'volume': 1.0,
                    'mute': False,
                    'description': f"{sink_name} (Output - Not Found)",
                    'type': 'sink',
                    'found': False
                }
        
        for source_name in self.target_sources:
            if source_name not in self.sources:
                print(f"Warning: Source {source_name} not found")
                self.sources[source_name] = {
                    'name': source_name,
                    'id': None,
                    'volume': 1.0,
                    'mute': False,
                    'description': f"{source_name} (Input - Not Found)",
                    'type': 'source',
                    'found': False
                }
    
    def get_all_devices(self) -> Dict:
        """Get all devices combined with type prefix to avoid conflicts"""
        all_devices = {}
        
        # Add sinks with prefix
        for name, info in self.sinks.items():
            all_devices[f"sink:{name}"] = info
        
        # Add sources with prefix  
        for name, info in self.sources.items():
            all_devices[f"source:{name}"] = info
            
        return all_devices
    
    def get_device_by_display_name(self, display_name: str):
        """Get device info from display name (with type prefix)"""
        all_devices = self.get_all_devices()
        return all_devices.get(display_name)
    
    def get_actual_device_name(self, display_name: str) -> str:
        """Extract actual device name from display name"""
        if display_name.startswith("sink:") or display_name.startswith("source:"):
            return display_name.split(":", 1)[1]
        return display_name
    
    def get_device_type_from_display(self, display_name: str) -> str:
        """Get device type from display name"""
        if display_name.startswith("sink:"):
            return "sink"
        elif display_name.startswith("source:"):
            return "source"
        return "unknown"
    
    def get_device_volume(self, display_name: str) -> float:
        """Get current volume for a device"""
        device = self.get_device_by_display_name(display_name)
        if not device or not device.get('found'):
            return device.get("volume", 1.0) if device else 1.0
        
        actual_name = self.get_actual_device_name(display_name)
        device_type = self.get_device_type_from_display(display_name)
        
        try:
            if device_type == 'sink':
                result = subprocess.run(
                    ["pactl", "list", "sinks"], 
                    capture_output=True, text=True, check=True
                )
            else:  # source
                result = subprocess.run(
                    ["pactl", "list", "sources"], 
                    capture_output=True, text=True, check=True
                )
            
            lines = result.stdout.split('\n')
            in_target_device = False
            
            for line in lines:
                line = line.strip()
                
                # Exact name matching
                if f"Name: {actual_name}" in line:
                    in_target_device = True
                elif in_target_device and "Volume:" in line:
                    # Find the volume percentage
                    match = re.search(r'(\d+)%', line)
                    if match:
                        volume = int(match.group(1)) / 100.0
                        device["volume"] = volume
                        return volume
                elif line.startswith("Name:") and in_target_device and actual_name not in line:
                    break
                    
        except subprocess.CalledProcessError as e:
            print(f"Error getting volume for {actual_name}: {e}")
        
        return device.get("volume", 1.0)
    
    def set_device_volume(self, display_name: str, volume: float) -> bool:
        """Set volume for a device"""
        device = self.get_device_by_display_name(display_name)
        if not device or not device.get('found'):
            print(f"Cannot control {display_name} - device not found")
            return False
        
        actual_name = self.get_actual_device_name(display_name)
        device_type = self.get_device_type_from_display(display_name)
        
        try:
            volume_percent = int(volume * 100)
            if device_type == 'sink':
                subprocess.run([
                    "pactl", "set-sink-volume", actual_name, f"{volume_percent}%"
                ], check=True, capture_output=True)
            else:  # source
                subprocess.run([
                    "pactl", "set-source-volume", actual_name, f"{volume_percent}%"
                ], check=True, capture_output=True)
            
            device["volume"] = volume
            print(f"Set {actual_name} ({device_type}) volume to {volume_percent}%")
            return True
            
        except subprocess.CalledProcessError as e:
            print(f"Failed to set volume for {actual_name}: {e}")
            return False
    
    def toggle_mute(self, display_name: str) -> bool:
        """Toggle mute for a device"""
        device = self.get_device_by_display_name(display_name)
        if not device or not device.get('found'):
            print(f"Cannot control {display_name} - device not found")
            return device.get("mute", False) if device else False
        
        actual_name = self.get_actual_device_name(display_name)
        device_type = self.get_device_type_from_display(display_name)
        
        try:
            current_mute = device.get("mute", False)
            new_mute = not current_mute
            
            if device_type == 'sink':
                subprocess.run([
                    "pactl", "set-sink-mute", actual_name, "1" if new_mute else "0"
                ], check=True, capture_output=True)
            else:  # source
                subprocess.run([
                    "pactl", "set-source-mute", actual_name, "1" if new_mute else "0"
                ], check=True, capture_output=True)
            
            device["mute"] = new_mute
            print(f"Set {actual_name} ({device_type}) mute to {new_mute}")
            return new_mute
            
        except subprocess.CalledProcessError as e:
            print(f"Failed to toggle mute for {actual_name}: {e}")
            return device.get("mute", False)
    
    def get_device_mute_state(self, display_name: str) -> bool:
        """Get current mute state for a device"""
        device = self.get_device_by_display_name(display_name)
        if not device or not device.get('found'):
            return device.get("mute", False) if device else False
        
        actual_name = self.get_actual_device_name(display_name)
        device_type = self.get_device_type_from_display(display_name)
        
        try:
            if device_type == 'sink':
                result = subprocess.run(
                    ["pactl", "list", "sinks"], 
                    capture_output=True, text=True, check=True
                )
            else:  # source
                result = subprocess.run(
                    ["pactl", "list", "sources"], 
                    capture_output=True, text=True, check=True
                )
            
            lines = result.stdout.split('\n')
            in_target_device = False
            
            for line in lines:
                line = line.strip()
                
                # Exact name matching
                if f"Name: {actual_name}" in line:
                    in_target_device = True
                elif in_target_device and "Mute:" in line:
                    is_muted = "yes" in line.lower()
                    device["mute"] = is_muted
                    return is_muted
                elif line.startswith("Name:") and in_target_device and actual_name not in line:
                    break
                    
        except subprocess.CalledProcessError as e:
            print(f"Error getting mute state for {actual_name}: {e}")
        
        return device.get("mute", False)

class AudioControllerGUI:
    def __init__(self, root):
        self.root = root
        self.controller = PipeWireController()
        self.sliders = {}
        self.mute_buttons = {}
        self.volume_labels = {}
        
        # Catppuccin Macchiato color palette
        self.colors = {
            "base": "#24273a",           # Base
            "mantle": "#1e2030",         # Mantle
            "crust": "#181926",          # Crust
            "text": "#cad3f5",           # Text
            "subtext0": "#a5adcb",       # Subtext 0
            "subtext1": "#b8c0e0",       # Subtext 1
            "surface0": "#363a4f",       # Surface 0
            "surface1": "#494d64",       # Surface 1
            "surface2": "#5b6078",       # Surface 2
            "overlay0": "#6e738d",       # Overlay 0
            "overlay1": "#8087a2",       # Overlay 1
            "overlay2": "#939ab7",       # Overlay 2
            "blue": "#8aadf4",           # Blue
            "lavender": "#b7bdf8",       # Lavender
            "sapphire": "#7dc4e4",       # Sapphire
            "sky": "#91d7e3",            # Sky
            "teal": "#8bd5ca",           # Teal
            "green": "#a6da95",          # Green
            "yellow": "#eed49f",         # Yellow
            "peach": "#f5a97f",          # Peach
            "maroon": "#ee99a0",         # Maroon
            "red": "#ed8796",            # Red
            "mauve": "#c6a0f6",          # Mauve
            "pink": "#f5bde6",           # Pink
            "flamingo": "#f0c6c6",       # Flamingo
            "rosewater": "#f4dbd6"       # Rosewater
        }
        
        # Creative device identifiers
        self.device_styles = {
            "Main-Output": {
                "color": self.colors["blue"],
                "emoji": "🔊"
            },
            "Spotify-Volume": {
                "color": self.colors["green"], 
                "emoji": "󰎇"
            },
            "Mic-Output": {
                "color": self.colors["red"],
                "emoji": ""
            },
            "Discord-Volume": {
                "color": self.colors["lavender"],
                "emoji": "💬"
            }
        }
        
        self.setup_gui()
        self.update_devices()
        
        # Start background updates
        self.update_thread = threading.Thread(target=self.background_updates, daemon=True)
        self.update_thread.start()
    
    def setup_gui(self):
        """Setup the GUI interface with Catppuccin Macchiato theme"""
        self.root.title("Audio Controller")
        self.root.geometry("500x600")
        self.root.resizable(True, True)
        
        # Configure customtkinter for Catppuccin Macchiato
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
        
        # Configure custom colors - single background
        self.root.configure(fg_color=self.colors["base"])
        
        # Main container with proper padding
        main_container = ctk.CTkFrame(
            self.root,
            fg_color=self.colors["base"],
            corner_radius=0
        )
        main_container.pack(fill="both", expand=True, padx=25, pady=25)
        
        # Scrollable frame with hidden scrollbar
        self.devices_frame = ctk.CTkScrollableFrame(
            main_container,
            fg_color=self.colors["base"],
            corner_radius=0,
            scrollbar_button_color=self.colors["base"],
            scrollbar_button_hover_color=self.colors["base"]
        )
        self.devices_frame.pack(fill="both", expand=True, padx=0, pady=0)
        
        # Hide the scrollbar completely
        self.hide_scrollbar()
    
    def hide_scrollbar(self):
        """Hide the scrollbar completely"""
        for child in self.devices_frame.winfo_children():
            if isinstance(child, ctk.CTkScrollbar):
                child.pack_forget()
            for grandchild in child.winfo_children():
                if isinstance(grandchild, ctk.CTkScrollbar):
                    grandchild.pack_forget()
    
    def get_device_style(self, device_name: str):
        """Get the style for a specific device"""
        return self.device_styles.get(device_name, {
            "color": self.colors["mauve"],
            "emoji": "⚙️"
        })
    
    def create_device_control(self, display_name: str, device_info: dict):
        """Create beautiful control elements for a device with colored outline"""
        actual_name = self.controller.get_actual_device_name(display_name)
        device_type = self.controller.get_device_type_from_display(display_name)
        found = device_info.get('found', False)
        
        # Get device style
        style = self.get_device_style(actual_name)
        
        # Main device frame with colored border (using border_color and border_width)
        device_frame = ctk.CTkFrame(
            self.devices_frame,
            fg_color=self.colors["surface0"],
            border_color=style["color"],  # Colored outline!
            border_width=2,  # Thicker border for visibility
            corner_radius=14,
            height=80
        )
        device_frame.pack(fill="x", pady=6, padx=0)
        device_frame.pack_propagate(False)
        
        # Content frame
        content_frame = ctk.CTkFrame(
            device_frame,
            fg_color=self.colors["surface0"]
        )
        content_frame.pack(fill="both", expand=True, padx=16, pady=12)
        
        # Device header with emoji and name
        header_frame = ctk.CTkFrame(
            content_frame,
            fg_color="transparent"
        )
        header_frame.pack(fill="x", pady=(0, 8))
        
        # Emoji and device name
        emoji_label = ctk.CTkLabel(
            header_frame,
            text=style["emoji"],
            font=ctk.CTkFont(size=16),
            text_color=style["color"],
            width=0
        )
        emoji_label.pack(side="left", padx=(0, 10))
        
        name_color = self.colors["text"] if found else self.colors["overlay0"]
        name_label = ctk.CTkLabel(
            header_frame,
            text=actual_name,
            font=ctk.CTkFont(size=13, weight="bold", family="Inter"),
            text_color=name_color,
            anchor="w",
            width=0
        )
        name_label.pack(side="left", fill="x", expand=True)
        
        # Control frame (only if device was found)
        if found:
            control_frame = ctk.CTkFrame(
                content_frame,
                fg_color="transparent"
            )
            control_frame.pack(fill="x", pady=0)
            
            # Volume slider with hover effects - using device color
            slider = ctk.CTkSlider(
                control_frame,
                from_=0,
                to=100,
                number_of_steps=100,
                command=lambda value, dn=display_name: self.on_slider_change(dn, value),
                progress_color=style["color"],
                button_color=self.colors["lavender"],
                button_hover_color=style["color"],
                fg_color=self.colors["surface1"],
                height=14
            )
            
            slider.pack(side="left", fill="x", expand=True, padx=(0, 12))
            self.sliders[display_name] = slider
            
            # Volume percentage label
            volume_label = ctk.CTkLabel(
                control_frame,
                text="100%",
                font=ctk.CTkFont(size=11, family="Inter"),
                text_color=self.colors["subtext1"],
                width=0
            )
            volume_label.pack(side="left", padx=(0, 10))
            self.volume_labels[display_name] = volume_label
            
            # Mute button with proper capitalization - using device color for hover
            mute_button = ctk.CTkButton(
                control_frame,
                text="Mute",
                height=28,
                command=lambda dn=display_name: self.toggle_mute_device(dn),
                fg_color=self.colors["surface1"],
                hover_color=style["color"],
                text_color=self.colors["text"],
                font=ctk.CTkFont(size=11, family="Inter"),
                corner_radius=8,
                width=0
            )
            mute_button.pack(side="left")
            self.mute_buttons[display_name] = mute_button
            
            # Set initial state
            self.update_device_display(display_name)
        else:
            # Simple disabled state
            disabled_label = ctk.CTkLabel(
                content_frame,
                text="🔌 Device not available",
                font=ctk.CTkFont(size=11, family="Inter"),
                text_color=self.colors["red"]
            )
            disabled_label.pack(pady=10)
    
    def update_device_display(self, display_name: str):
        """Update the display for a specific device"""
        device = self.controller.get_device_by_display_name(display_name)
        if not device:
            return
        
        # Only update if device was found and has controls
        if not device.get('found') or display_name not in self.sliders:
            return
        
        # Update volume
        current_volume = self.controller.get_device_volume(display_name)
        if display_name in self.sliders:
            self.sliders[display_name].set(current_volume * 100)
            self.volume_labels[display_name].configure(text=f"{int(current_volume * 100)}%")
        
        # Update mute button
        is_muted = self.controller.get_device_mute_state(display_name)
        button = self.mute_buttons.get(display_name)
        if button:
            style = self.get_device_style(self.controller.get_actual_device_name(display_name))
            
            if is_muted:
                button.configure(
                    text="Unmute",
                    fg_color=self.colors["red"],
                    hover_color=self.colors["maroon"],
                    text_color=self.colors["base"]
                )
            else:
                button.configure(
                    text="Mute",
                    fg_color=self.colors["surface1"],
                    hover_color=style["color"],
                    text_color=self.colors["text"]
                )
    
    def on_slider_change(self, display_name: str, value: float):
        """Handle slider value changes"""
        volume = value / 100.0
        self.volume_labels[display_name].configure(text=f"{int(value)}%")
        
        # Update volume in controller
        success = self.controller.set_device_volume(display_name, volume)
    
    def toggle_mute_device(self, display_name: str):
        """Toggle mute for a device"""
        is_muted = self.controller.toggle_mute(display_name)
        button = self.mute_buttons[display_name]
        
        actual_name = self.controller.get_actual_device_name(display_name)
        style = self.get_device_style(actual_name)
        
        if is_muted:
            button.configure(
                text="Unmute",
                fg_color=self.colors["red"],
                hover_color=self.colors["maroon"],
                text_color=self.colors["base"]
            )
        else:
            button.configure(
                text="Mute",
                fg_color=self.colors["surface1"],
                hover_color=style["color"],
                text_color=self.colors["text"]
            )
    
    def refresh_devices(self):
        """Refresh the list of devices"""
        self.controller.load_devices()
        self.update_devices()
    
    def update_devices(self):
        """Update the devices display"""
        # Clear existing controls
        for widget in self.devices_frame.winfo_children():
            widget.destroy()
        
        self.sliders.clear()
        self.mute_buttons.clear()
        self.volume_labels.clear()
        
        # Create controls for each device
        all_devices = self.controller.get_all_devices()
        
        if not all_devices:
            no_devices_frame = ctk.CTkFrame(
                self.devices_frame,
                fg_color=self.colors["surface0"],
                border_color=self.colors["overlay0"],
                border_width=2,
                corner_radius=14,
                height=80
            )
            no_devices_frame.pack(fill="x", pady=8, padx=0)
            no_devices_frame.pack_propagate(False)
            
            no_devices_label = ctk.CTkLabel(
                no_devices_frame,
                text="🎚️ No audio devices found",
                font=ctk.CTkFont(size=13, family="Inter"),
                text_color=self.colors["subtext0"],
                justify="center"
            )
            no_devices_label.pack(expand=True)
            return
        
        for display_name, device_info in all_devices.items():
            self.create_device_control(display_name, device_info)
    
    def background_updates(self):
        """Background thread to update device states"""
        while True:
            try:
                # Update all device displays
                all_devices = self.controller.get_all_devices()
                for display_name in list(all_devices.keys()):
                    self.root.after(0, lambda dn=display_name: self.update_device_display(dn))
                
                time.sleep(2)  # Update every 2 seconds
                
            except Exception as e:
                print(f"Background update error: {e}")
                time.sleep(5)

def main():
    # Check if pactl is available
    try:
        subprocess.run(["pactl", "list", "sinks", "short"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("Error: pactl is not available")
        print("Please ensure PulseAudio or PipeWire is installed")
        messagebox.showerror("Error", "pactl is not available. Please install PulseAudio or PipeWire.")
        return
    
    root = ctk.CTk()
    app = AudioControllerGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()

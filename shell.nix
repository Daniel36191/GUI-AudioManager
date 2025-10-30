{ pkgs ? import <nixpkgs> {} }:

pkgs.mkShell {
  buildInputs = with pkgs; [
    # Python with tkinter
    python3
    python3Packages.tkinter
    python3Packages.customtkinter
    python313Packages.pasimple
    
    # Tkinter dependencies
    tk
    tcl
    
    # PipeWire tools
    pipewire
    wireplumber
    
    # Audio utilities
    pulseaudio  # for pactl fallback
  ];

  shellHook = ''
    echo "PipeWire Audio Controller Environment Ready"
    echo "Run: python pipewire_controller.py"
  '';
}
#!/usr/bin/env python3
"""
Patch for diffusers torch_utils.py to handle missing torch.xpu in PyTorch < 2.2
This script modifies the installed diffusers package to fix the AttributeError:
    AttributeError: module 'torch' has no attribute 'xpu'
"""

import os
import sys
import site

def find_diffusers_torch_utils():
    """Find the torch_utils.py file in the installed diffusers package."""
    for path in site.getsitepackages():
        torch_utils_path = os.path.join(path, 'diffusers', 'utils', 'torch_utils.py')
        if os.path.exists(torch_utils_path):
            return torch_utils_path
    # Also check user site packages
    user_site = site.getusersitepackages()
    if user_site:
        torch_utils_path = os.path.join(user_site, 'diffusers', 'utils', 'torch_utils.py')
        if os.path.exists(torch_utils_path):
            return torch_utils_path
    return None

def patch_torch_utils(filepath):
    """Patch the torch_utils.py file to handle missing torch.xpu."""
    with open(filepath, 'r') as f:
        content = f.read()

    # Look for the line with "xpu": torch.xpu.empty_cache
    lines = content.split('\n')
    patched = False

    for i, line in enumerate(lines):
        if '"xpu": torch.xpu.empty_cache' in line or "'xpu': torch.xpu.empty_cache" in line:
            # Replace with a try-except or hasattr check
            # Original line might be in a dictionary like:
            #     "xpu": torch.xpu.empty_cache,
            # We need to handle missing torch.xpu

            # Find the dictionary definition
            for j in range(max(0, i-10), min(len(lines), i+10)):
                if '_empty_cache_functions' in lines[j] or 'empty_cache_functions' in lines[j]:
                    # This is the dictionary definition
                    # We need to modify the entire dictionary or just this line
                    # Let's replace just this line with a conditional
                    old_line = lines[i]
                    # Replace with: "xpu": torch.xpu.empty_cache if hasattr(torch, 'xpu') else None,
                    new_line = old_line.replace('torch.xpu.empty_cache', 'torch.xpu.empty_cache if hasattr(torch, "xpu") else None')
                    lines[i] = new_line
                    patched = True
                    print(f"Patched line {i+1}: {old_line.strip()} -> {new_line.strip()}")
                    break

    if patched:
        with open(filepath, 'w') as f:
            f.write('\n'.join(lines))
        print(f"Successfully patched {filepath}")
        return True
    else:
        print(f"Could not find the xpu line to patch in {filepath}")
        print("Trying alternative patch method...")
        return patch_alternative(filepath)

def patch_alternative(filepath):
    """Alternative patch method - add a try-except at the module level."""
    with open(filepath, 'r') as f:
        content = f.read()

    # Add import at the top if not present
    if 'import torch' not in content.split('\n')[0:20]:
        lines = content.split('\n')
        # Find where imports end
        for i, line in enumerate(lines):
            if line.strip() and not line.startswith(('#', 'import', 'from')):
                # Insert import before first non-import line
                lines.insert(i, 'import torch')
                break

    # Look for the _empty_cache_functions dictionary
    lines = content.split('\n')
    for i, line in enumerate(lines):
        if '_empty_cache_functions' in line or 'empty_cache_functions' in line:
            # Found the dictionary, need to see its structure
            # Let's find where it ends
            j = i
            while j < len(lines) and not (lines[j].strip() and lines[j][0].isalnum() and '=' not in lines[j]):
                j += 1

            # Now patch the xpu line within i:j range
            for k in range(i, j):
                if '"xpu"' in lines[k] or "'xpu'" in lines[k]:
                    # Replace the entire dictionary with a patched version
                    # Actually, let's just add a monkey patch after the dictionary
                    patch_code = '''
# Monkey patch for PyTorch < 2.2 without xpu support
try:
    import torch
    if not hasattr(torch, 'xpu'):
        # Create a dummy xpu module
        class DummyXPU:
            @staticmethod
            def empty_cache():
                pass
            @staticmethod
            def is_available():
                return False
        torch.xpu = DummyXPU()
except ImportError:
    pass
'''
                    # Insert after the dictionary
                    lines.insert(j, patch_code)
                    with open(filepath, 'w') as f:
                        f.write('\n'.join(lines))
                    print(f"Added monkey patch to {filepath}")
                    return True

    print(f"Could not patch {filepath} using alternative method")
    return False

def main():
    """Main function to apply the patch."""
    torch_utils_path = find_diffusers_torch_utils()

    if not torch_utils_path:
        print("ERROR: Could not find diffusers/utils/torch_utils.py")
        print("Make sure diffusers is installed.")
        sys.exit(1)

    print(f"Found torch_utils.py at: {torch_utils_path}")

    # Backup the original file
    backup_path = torch_utils_path + '.backup'
    import shutil
    shutil.copy2(torch_utils_path, backup_path)
    print(f"Created backup at: {backup_path}")

    # Try to patch
    if patch_torch_utils(torch_utils_path):
        print("Patch applied successfully!")
    else:
        print("Failed to apply patch. Restoring backup...")
        shutil.copy2(backup_path, torch_utils_path)
        print("Backup restored.")
        sys.exit(1)

if __name__ == '__main__':
    main()
"""
Simple diagram image generator using Python
Generates images from Mermaid diagrams using online API
"""

import os
import re
import base64
import urllib.parse
import urllib.request
from pathlib import Path

def extract_mermaid_diagrams(md_file):
    """Extract all mermaid code blocks from markdown file"""
    with open(md_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Extract mermaid blocks
    pattern = r'```mermaid\n(.*?)```'
    diagrams = re.findall(pattern, content, re.DOTALL)
    return diagrams

def generate_image_url(mermaid_code):
    """Generate image URL using mermaid.ink API"""
    # Encode mermaid code to base64
    encoded = base64.b64encode(mermaid_code.encode('utf-8')).decode('utf-8')
    # Create URL
    url = f"https://mermaid.ink/img/{encoded}"
    return url

def download_image(url, output_path):
    """Download image from URL"""
    try:
        urllib.request.urlretrieve(url, output_path)
        return True
    except Exception as e:
        print(f"    ✗ Error downloading: {e}")
        return False

def main():
    print("=" * 70)
    print("DIAGRAM IMAGE GENERATOR (Python)")
    print("=" * 70)
    print("\nGenerating images from Mermaid diagrams...")
    print("Using mermaid.ink API (no installation required)\n")
    
    # Create output directory
    output_dir = Path("docs/diagrams/images")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Get all diagram files
    diagram_dir = Path("docs/diagrams")
    md_files = list(diagram_dir.glob("*.md"))
    md_files = [f for f in md_files if f.name != "README.md"]
    
    print(f"Found {len(md_files)} diagram files\n")
    
    total_diagrams = 0
    generated = 0
    
    for md_file in sorted(md_files):
        print(f"Processing: {md_file.name}")
        
        # Extract diagrams
        diagrams = extract_mermaid_diagrams(md_file)
        print(f"  Found {len(diagrams)} diagrams")
        
        # Generate images
        for i, diagram in enumerate(diagrams, 1):
            total_diagrams += 1
            
            # Create output filename
            base_name = md_file.stem
            output_file = output_dir / f"{base_name}_diagram_{i}.png"
            
            # Generate and download image
            try:
                url = generate_image_url(diagram)
                if download_image(url, output_file):
                    print(f"    ✓ Generated: {output_file.name}")
                    generated += 1
                else:
                    print(f"    ✗ Failed: {output_file.name}")
            except Exception as e:
                print(f"    ✗ Error: {e}")
        
        print()
    
    print("=" * 70)
    print("GENERATION COMPLETE")
    print("=" * 70)
    print(f"\nTotal diagrams found: {total_diagrams}")
    print(f"Successfully generated: {generated}")
    print(f"Failed: {total_diagrams - generated}")
    print(f"\nImages saved to: {output_dir}")
    print("\n✓ You can now add these PNG images to your report!")

if __name__ == "__main__":
    main()

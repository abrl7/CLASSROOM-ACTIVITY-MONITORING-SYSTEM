"""
Generate PNG/SVG images from Mermaid diagrams for report inclusion
Requires: npm install -g @mermaid-js/mermaid-cli
"""

import os
import subprocess
import glob

def generate_images():
    """Generate images from all Mermaid diagrams"""
    
    # Create output directory
    output_dir = "docs/diagrams/images"
    os.makedirs(output_dir, exist_ok=True)
    
    # Get all markdown files with diagrams
    diagram_files = glob.glob("docs/diagrams/*.md")
    
    print("=" * 60)
    print("DIAGRAM IMAGE GENERATOR")
    print("=" * 60)
    print(f"\nFound {len(diagram_files)} diagram files")
    print(f"Output directory: {output_dir}\n")
    
    # Check if mmdc is installed
    try:
        subprocess.run(["mmdc", "--version"], capture_output=True, check=True)
        print("✓ Mermaid CLI (mmdc) is installed\n")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("✗ Mermaid CLI not found!")
        print("\nTo install:")
        print("  npm install -g @mermaid-js/mermaid-cli")
        print("\nOr use online tools:")
        print("  1. https://mermaid.live/ - Paste code and download")
        print("  2. https://mermaid.ink/ - Generate image URLs")
        print("  3. VS Code Mermaid extension - Export diagrams")
        return
    
    # Process each file
    for md_file in diagram_files:
        filename = os.path.basename(md_file)
        print(f"Processing: {filename}")
        
        # Read file and extract mermaid blocks
        with open(md_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Extract mermaid code blocks
        import re
        mermaid_blocks = re.findall(r'```mermaid\n(.*?)```', content, re.DOTALL)
        
        print(f"  Found {len(mermaid_blocks)} diagrams")
        
        # Generate image for each block
        for i, block in enumerate(mermaid_blocks, 1):
            # Create temp mermaid file
            temp_mmd = f"temp_diagram_{i}.mmd"
            with open(temp_mmd, 'w', encoding='utf-8') as f:
                f.write(block)
            
            # Generate output filename
            base_name = filename.replace('.md', '')
            output_file = os.path.join(output_dir, f"{base_name}_diagram_{i}.png")
            
            # Generate PNG
            try:
                subprocess.run([
                    "mmdc",
                    "-i", temp_mmd,
                    "-o", output_file,
                    "-b", "white",
                    "-w", "1920",
                    "-H", "1080"
                ], check=True, capture_output=True)
                print(f"    ✓ Generated: {os.path.basename(output_file)}")
            except subprocess.CalledProcessError as e:
                print(f"    ✗ Failed to generate diagram {i}: {e}")
            finally:
                # Clean up temp file
                if os.path.exists(temp_mmd):
                    os.remove(temp_mmd)
        
        print()
    
    print("=" * 60)
    print("GENERATION COMPLETE")
    print("=" * 60)
    print(f"\nImages saved to: {output_dir}")
    print("\nYou can now add these images to your report!")

if __name__ == "__main__":
    generate_images()

import os
from PIL import Image, ImageDraw, ImageFont

def generate_demo_gif(output_path: str = "demo.gif"):
    width, height = 1100, 620
    bg_color = (30, 30, 46)        # #1e1e2e
    header_color = (49, 50, 68)    # #313244
    text_white = (205, 214, 244)   # #cdd6f4
    text_cyan = (137, 220, 235)    # #89dceb
    text_green = (166, 227, 161)   # #a6e3a1
    text_yellow = (249, 226, 175)  # #f9e2af
    text_magenta = (203, 166, 247) # #cba6f7
    text_dim = (108, 112, 134)     # #6c7086

    # Load monospace font or default
    try:
        font = ImageFont.truetype("consola.ttf", 16)
        bold_font = ImageFont.truetype("consolab.ttf", 16)
        title_font = ImageFont.truetype("consolab.ttf", 18)
    except Exception:
        font = ImageFont.load_default()
        bold_font = font
        title_font = font

    frames = []

    def draw_terminal_base(draw):
        # Window background
        draw.rectangle([0, 0, width, height], fill=bg_color)
        
        # Window header bar
        draw.rectangle([0, 0, width, 36], fill=header_color)
        
        # Window buttons (macOS style)
        draw.ellipse([15, 12, 27, 24], fill=(243, 139, 168))  # Red
        draw.ellipse([35, 12, 47, 24], fill=(249, 226, 175))  # Yellow
        draw.ellipse([55, 12, 67, 24], fill=(166, 227, 161))  # Green
        
        # Window Title
        draw.text((width // 2 - 80, 8), "cortex — terminal", font=title_font, fill=text_dim)

    # Frame 1: Startup Header
    img1 = Image.new("RGB", (width, height), bg_color)
    d1 = ImageDraw.Draw(img1)
    draw_terminal_base(d1)
    
    # Status Header
    d1.rectangle([20, 55, width - 20, 95], outline=(137, 220, 235), width=1)
    d1.text((35, 65), "cortex • DeepSeek-V4-Pro (custom) • d:\\workspace", font=bold_font, fill=text_cyan)
    d1.text((20, 110), "Type '/' for commands, 'exit' to quit.", font=font, fill=text_dim)
    d1.text((20, 150), "> ", font=bold_font, fill=text_cyan)
    
    for _ in range(3):
        frames.append(img1)

    # Frame 2: User Typing Prompt
    img2 = img1.copy()
    d2 = ImageDraw.Draw(img2)
    d2.rectangle([20, 145, width - 20, 175], fill=bg_color)
    d2.text((20, 150), "> Fetch Tokyo weather forecast using wttr.in", font=bold_font, fill=text_white)
    
    for _ in range(4):
        frames.append(img2)

    # Frame 3: Tool Synthesis Execution
    img3 = img2.copy()
    d3 = ImageDraw.Draw(img3)
    d3.text((20, 195), "⏺ execute_command(command=\"python -c 'import requests; print(requests.get(\"https://wttr.in/Tokyo?format=3\").text)'\")", font=font, fill=text_cyan)
    d3.text((40, 225), "╵ Tokyo: ⛅️ +22°C", font=font, fill=text_dim)
    
    for _ in range(5):
        frames.append(img3)

    # Frame 4: AI Response
    img4 = img3.copy()
    d4 = ImageDraw.Draw(img4)
    d4.text((20, 270), "● Cortex", font=bold_font, fill=text_cyan)
    d4.text((20, 300), "Current weather in Tokyo is ⛅️ +22°C (Partly Cloudy).", font=font, fill=text_white)
    d4.text((20, 350), "> ", font=bold_font, fill=text_cyan)
    
    for _ in range(4):
        frames.append(img4)

    # Frame 5: Slash Command Dropdown Menu
    img5 = img4.copy()
    d5 = ImageDraw.Draw(img5)
    d5.rectangle([20, 345, width - 20, 375], fill=bg_color)
    d5.text((20, 350), "> /sw", font=bold_font, fill=text_yellow)
    
    # Dropdown popup
    d5.rectangle([40, 380, 480, 530], fill=header_color, outline=text_cyan, width=1)
    d5.text((55, 395), "/swarm       Deploy 100 parallel sub-agent workers", font=bold_font, fill=text_yellow)
    d5.text((55, 425), "/shadow      Monitor command execution & auto-heal", font=font, fill=text_white)
    d5.text((55, 455), "/symbols     Parse source file AST symbols", font=font, fill=text_white)
    d5.text((55, 485), "/skills      Manage persistent reusable skills", font=font, fill=text_white)

    for _ in range(6):
        frames.append(img5)

    # Save animated GIF
    frames[0].save(
        output_path,
        save_all=True,
        append_images=frames[1:],
        duration=700,
        loop=0
    )
    print(f"Successfully generated high-resolution demo GIF at: {output_path}")

if __name__ == "__main__":
    generate_demo_gif()

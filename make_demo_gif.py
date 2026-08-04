import os
from PIL import Image, ImageDraw, ImageFont

def generate_demo_gif(output_path: str = "demo.gif"):
    width, height = 1100, 640
    bg_color = (30, 30, 46)        # #1e1e2e
    header_color = (49, 50, 68)    # #313244
    text_white = (205, 214, 244)   # #cdd6f4
    text_cyan = (137, 220, 235)    # #89dceb
    text_green = (166, 227, 161)   # #a6e3a1
    text_yellow = (249, 226, 175)  # #f9e2af
    text_magenta = (203, 166, 247) # #cba6f7
    text_dim = (108, 112, 134)     # #6c7086

    try:
        font = ImageFont.truetype("consola.ttf", 15)
        bold_font = ImageFont.truetype("consolab.ttf", 15)
        title_font = ImageFont.truetype("consolab.ttf", 17)
    except Exception:
        font = ImageFont.load_default()
        bold_font = font
        title_font = font

    frames = []

    def draw_terminal_base(draw):
        draw.rectangle([0, 0, width, height], fill=bg_color)
        draw.rectangle([0, 0, width, 34], fill=header_color)
        draw.ellipse([15, 10, 27, 22], fill=(243, 139, 168))  # Red
        draw.ellipse([35, 10, 47, 22], fill=(249, 226, 175))  # Yellow
        draw.ellipse([55, 10, 67, 22], fill=(166, 227, 161))  # Green
        draw.text((width // 2 - 80, 7), "cortex — terminal", font=title_font, fill=text_dim)

    # Frame 1: Startup Logo Header
    img1 = Image.new("RGB", (width, height), bg_color)
    d1 = ImageDraw.Draw(img1)
    draw_terminal_base(d1)
    
    d1.rectangle([30, 45, width - 30, 165], outline=text_cyan, width=1)
    d1.text((50, 55), "  C O R T E X  ", font=bold_font, fill=text_cyan)
    d1.text((50, 80), "  Autonomous AI Terminal Agent Engine  ·  v0.2.0", font=font, fill=text_white)
    d1.text((50, 110), "  model: DeepSeek-V4-Pro  ·  session: default  ·  path: d:\\workspace", font=font, fill=text_dim)
    d1.text((50, 135), "  type / for commands  ·  type /help for menu  ·  press Ctrl+C to exit", font=font, fill=text_dim)
    
    d1.text((30, 180), "───────────────────────────────────────────────────────────────────────────────────", font=font, fill=text_dim)
    d1.text((30, 210), "❯ ", font=bold_font, fill=text_cyan)
    
    for _ in range(3):
        frames.append(img1)

    # Frame 2: User Typing Prompt
    img2 = img1.copy()
    d2 = ImageDraw.Draw(img2)
    d2.rectangle([30, 205, width - 30, 235], fill=bg_color)
    d2.text((30, 210), "❯ Fetch Tokyo weather forecast using wttr.in", font=bold_font, fill=text_white)
    
    for _ in range(4):
        frames.append(img2)

    # Frame 3: Tool Execution
    img3 = img2.copy()
    d3 = ImageDraw.Draw(img3)
    d3.text((30, 255), "⏺ execute_command (command=\"python -c 'import requests; print(requests.get(\"https://wttr.in/Tokyo?format=3\").text)'\")", font=font, fill=text_cyan)
    d3.text((50, 285), "└ Tokyo: ⛅️ +22°C", font=font, fill=text_dim)
    
    for _ in range(5):
        frames.append(img3)

    # Frame 4: AI Response
    img4 = img3.copy()
    d4 = ImageDraw.Draw(img4)
    d4.text((30, 330), "● Cortex", font=bold_font, fill=text_cyan)
    d4.text((30, 360), "Current weather in Tokyo is ⛅️ +22°C (Partly Cloudy).", font=font, fill=text_white)
    d4.text((30, 410), "❯ ", font=bold_font, fill=text_cyan)
    
    for _ in range(4):
        frames.append(img4)

    # Frame 5: Slash Command Dropdown Menu
    img5 = img4.copy()
    d5 = ImageDraw.Draw(img5)
    d5.rectangle([30, 405, width - 30, 435], fill=bg_color)
    d5.text((30, 410), "❯ /sw", font=bold_font, fill=text_yellow)
    
    d5.rectangle([50, 440, 490, 580], fill=header_color, outline=text_cyan, width=1)
    d5.text((65, 455), "/swarm       Deploy 100 parallel sub-agent matrix", font=bold_font, fill=text_yellow)
    d5.text((65, 485), "/shadow      Monitor command execution & auto-heal", font=font, fill=text_white)
    d5.text((65, 515), "/symbols     Parse source file AST symbols", font=font, fill=text_white)
    d5.text((65, 545), "/skills      Manage persistent reusable skills", font=font, fill=text_white)

    for _ in range(6):
        frames.append(img5)

    frames[0].save(
        output_path,
        save_all=True,
        append_images=frames[1:],
        duration=700,
        loop=0
    )
    print(f"Successfully updated demo GIF at: {output_path}")

if __name__ == "__main__":
    generate_demo_gif()

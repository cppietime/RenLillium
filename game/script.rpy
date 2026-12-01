# The script of the game goes in this file.

# Declare characters used by this game. The color argument colorizes the
# name of the character.

define lillie = Character("Lillie")
define elio = Character("[global_state['characters']['elio']['display_name']]")
define professor_kukui = Character("Professor Kukui")
define student_a = Character("Student A")

# The game starts here.

init python:
    initialize()

label before_main_menu:

    return

label start:

    play music "audio/lillie.mp3" volume 0.5

    $ global_state["characters"]["lillie"]["expression"] = "neutral"

    scene bedroom

    while True:

        $ renpy.show(f"lillie {global_state['characters']['lillie']['expression']}")

        $ interact_menu()

        $ save_state()

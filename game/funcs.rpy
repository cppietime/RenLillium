init python:

    import json
    import os

    global_state = {
        "characters": {},
        "flags": {},
        "variables": {},
        "player_name": "Elio",
        "initialized": False,
        "loaded": False
    }

    global_data = {
        "interaction_types": {},
        "interactions": {},
        "dialog": {},
        "response_pools": {}
    }

    SAVE_FILE = os.path.join(config.savedir, "global_state.json")

    def initialize():
        if global_state["initialized"]:
            return
        config.log = "log.txt"
        config.keymap['game_menu'].remove('mouseup_3')
        load_variables()
        load_characters()
        load_interactions()
        load_bgs()
        renpy.log(json.dumps(global_data["interaction_types"], indent=2))
        renpy.log(json.dumps(global_data["dialog"], indent=2))
        global_state["initialized"] = True
    
    def load_state():
        if os.path.exists(SAVE_FILE):
            with open(SAVE_FILE) as file:
                global_state.update(json.load(file))
            renpy.log(f"Read {global_state} from {SAVE_FILE}")
    
    config.save_on_mobile_background = False
    config.after_init_callbacks.append(load_state)
    
    def save_state():
        os.makedirs(config.savedir, exist_ok=True)
        with open(SAVE_FILE, 'w') as file:
            json.dump(global_state, file)
            file.flush()
            os.fsync(file.fileno())
        renpy.log(f"Wrote {global_state} to {SAVE_FILE}")

    def load_json(filename, encoding="utf-8"):
        with renpy.open_file(filename, encoding=encoding) as file:
            return json.load(file)

    def load_variables():
        d = load_json("data/variables.json")
        for flag, data in d["flags"].items():
            global_state["flags"][flag] = data.get("default", False)
        for variable, data in d["variables"].items():
            global_state["variables"][variable] = data.get("default", 0)
    
    def load_characters():
        d = load_json("data/characters.json")
        for character, data in d["characters"].items():
            display_name = data.get("display_name", character)
            default = data.get("default_outfit", "default")
            outfits = data.get("outfits", [default])
            expressions = data.get("expressions", [])
            register_character_images(character, outfits, expressions, default)
            global_state["characters"][character] = {
                "outfit": default,
                "display_name": display_name,
                "expression": expressions[0] if expressions else None
            }
    
    def load_bgs():
        d = load_json("data/backgrounds.json")
        for bg, img in d["bg"].items():
            file = img["file"]
            if renpy.loadable(file):
                renpy.image(("bg", bg), file)
        for bg, img in d["cg"].items():
            file = img["file"]
            if renpy.loadable(file):
                renpy.image(bg, file)
    
    def load_interactions():
        d = load_json("data/interactions.json")
        for typename, typedata in d["types"].items():
            categories = global_data["interaction_types"][typename] = {
                "display_name": typedata["display_name"],
                "categories": {}
            }
            for category, cdata in typedata["categories"].items():
                options = categories["categories"][category] = {
                    "display_name": cdata["display_name"],
                    "options": {}
                }
                for option, odata in cdata["options"].items():
                    options["options"][option] = odata["id"]
                    global_data["interactions"][odata["id"]] = {
                        **odata,
                        "type": typename,
                        "category": category,
                        "option": option
                    }
                    response_pool = odata.get("response_pool")
                    if response_pool and renpy.loadable(f'data/dialog/{response_pool}.json'):
                        responses = load_json(f'data/dialog/{response_pool}.json')
                        global_data["dialog"][response_pool] = {
                            "type": "dialog",
                            "responses": responses["responses"]
                        }
                    scene = odata.get("scene")
                    if scene:
                        global_data["dialog"][response_pool] = {
                            "type": "scene",
                            "scene": scene
                        }

    def register_character_images(character, outfits, expressions, default):
        for expression in expressions:
            conditions = []

            for outfit in outfits:
                path = f'images/characters/{character}/{outfit}/{expression}.png'

                conditions.extend([f"global_state['characters']['{character}']['outfit'] == '{outfit}'", path])
            
            conditions.extend(["True", f'images/characters/{character}/{default}/{expression}.png'])
            renpy.image((character, expression), At(ConditionSwitch(*conditions), fit_char))


    def show_character_sprite(character, expression):
        renpy.show((character, expression))
    
    def exec_effect(effect):
        match effect["type"]:
            case "set_flag":
                flag = effect["flag"]
                global_state["flags"][flag] = True
            case "set_variable":
                variable = effect["variable"]
                value = effect["value"]
                global_state["variables"][variable] = value
            case "add_variable":
                variable = effect["variable"]
                value = effect["value"]
                global_state["variables"][variable] = global_state["variables"].get(variable, 0)
    
    def eval_predicate(predicate):
        match predicate["type"]:
            case "flag":
                flag = predicate["flag"]
                return global_state["flags"].get(flag, False)
            case "variable":
                variable = predicate["variable"]
                target = predicate["value"]
                value = global_state["variables"].get(variable, 0)
                match predicate["operation"]:
                    case "eq":
                        return value == target
                    case "ne":
                        return value != target
                    case "gt":
                        return value > target
                    case "gte":
                        return value >= target
                    case "lt":
                        return value < target
                    case "lte":
                        return value <= target
            case "compound":
                children = predicate["children"]
                match predicate["operation"]:
                    case "any":
                        return any(map(eval_predicate, children))
                    case "all":
                        return all(map(eval_predicate, children))
                    case "not_any":
                        return not any(map(eval_predicate, children))
                    case "not_all":
                        return not all(map(eval_predicate, children))

    def select_response(responses):
        rev_keys = {}
        choices = []
        weights = []
        level = global_state["variables"]["level"]
        for response in responses:
            if level < response["min_level"] or level > response["max_level"]:
                continue
            if not all(map(eval_predicate, response.get("predicates", []))):
                continue
            rev_keys[response["id"]] = response
            choices.append(response["id"])
            weights.append(response["weight"])
        if not choices:
            renpy.log('ERROR: No valid responses')
        choice = renpy.random.choices(choices, weights=weights)[0]
        return rev_keys[choice]
    
    def play_interaction(interaction_id):
        interaction = global_data["interactions"][interaction_id]

        # Update outfit if it is an outfit interaction.
        if (interaction["type"] == "do" and interaction["category"] == "outfit") or \
            (interaction["type"] == "gift" and interaction["category"] == "clothes"):
            global_state["characters"]["lillie"]["outfit"] = interaction["option"]
        
        # Update background if appropriate
        bg = interaction.get("background", None)
        if bg:
            renpy.scene()
            renpy.show((f"bg {bg}"))
            renpy.with_statement(dissolve)
        
        if "response_pool" in interaction:
            dialog = select_response(global_data["dialog"][interaction["response_pool"]]["responses"])
            play_dialog(dialog)
        elif "scene" in interaction:
            renpy.call(interaction["scene"])
        for effect in interaction.get("effects", []):
            exec_effect(effect)
        
        # Restore background
        if bg:
            renpy.scene()
            renpy.show(("bg bedroom"))
            renpy.with_statement(dissolve)

        # Update money and affection
        global_state["variables"]["money"] -= interaction.get("price", 0)
        global_state["variables"]["affection"] += interaction.get("affection_reward", 0)
        
        # Increase money per interaction by current level
        income = global_state["variables"]["level"]
        global_state["variables"]["money"] += income

        # Check for level up
        level = lambda: global_state["variables"]["level"]
        affection = lambda: global_state["variables"]["affection"]
        max_affection = lambda: global_state["variables"]["max_affection"]
        while affection() >= max_affection() and level() < 20:
            global_state["variables"]["affection"] -= max_affection()
            global_state["variables"]["max_affection"] += 10
            global_state["variables"]["level"] += 1


    def play_dialog(dialog):
        content = dialog["content"]
        for step in content:
            if "character" in step:
                # Display a sprite
                c_obj = step["character"]
                character = c_obj["character_name"]
                expression = c_obj["expression"]
                global_state["characters"][character]["expression"] = expression
                show_character_sprite(character, expression)
            
            if "dialogue" in step:
                # Show dialog
                what = step["dialogue"]
                what = what.replace("Elio", global_state["characters"]["elio"]["display_name"])
                who = step.get("speaker", None)
                if who:
                    who = global_state["characters"].get(who, {}).get("display_name", who)
                renpy.say(who, what)
        
        for effect in dialog.get("effects", []):
            exec_effect(effect)
    
    def interact_category_menu(type_, category):
        choices = [(global_data["interaction_types"][type_]["categories"][category]["display_name"], None)]
        level = global_state["variables"]["level"]
        money = global_state["variables"]["money"]
        for option, opt_id in global_data["interaction_types"][type_]["categories"][category]["options"].items():
            data = global_data["interactions"][opt_id]
            if level < data["min_unlock_level"]:
                continue
            if not all(map(eval_predicate, data.get("predicates", []))):
                continue
            if money < data.get("price", 0):
                continue
            choices.append((data["display_name"], opt_id))
        choices.append(("Back", "~Back~"))
        choice = renpy.display_menu(choices, screen="interaction_choice")
        if choice == "~Back~":
            interact_type_menu(type_)
        else:
            play_interaction(choice)
    
    def interact_type_menu(type_):
        choices = [(global_data["interaction_types"][type_]["display_name"], None)]
        for category, data in global_data["interaction_types"][type_]["categories"].items():
            choices.append((data["display_name"], category))
        choices.append(("Back", "~Back~"))
        choice = renpy.display_menu(choices, screen="interaction_choice")
        if choice == "~Back~":
            interact_menu()
        else:
            interact_category_menu(type_, choice)

    def interact_menu():
        choices = [("What to do?", None)]
        for itype, data in global_data["interaction_types"].items():
            choices.append((data["display_name"], itype))
        choices.append(("Set Name", "~name~"))
        choice = renpy.display_menu(choices, screen="interaction_choice")
        if choice == "~name~":
            new_name = renpy.input("What is your name?", default=global_state["characters"]["elio"]["display_name"])
            if new_name:
                global_state["characters"]["elio"]["display_name"] = new_name
        else:
            interact_type_menu(choice)

    
# pyright: reportAttributeAccessIssue=false
import json
import kipy


def UpdateBoardComponents():
    

    # Connect to the currently running KiCad instance
    kicad = kipy.KiCad()

    # Print connected KiCad version
    kicad_version = kicad.get_version()
    print(f"Connected to KiCad {kicad_version}")
    # Get currently opened PCB board
    board = kicad.get_board()

    # Get all footprints placed on the board
    footprints = board.get_footprints()


    # Dictionaries indexed by footprint UUID
    reference_by_id = {}
    value_by_id = {}


    # Iterate through every footprint on the PCB
    for footprint in footprints:

        # Every footprint contains visible texts + metadata fields
        fields = footprint.texts_and_fields

        for field in fields:  # type: ignore

            # Some entries are plain BoardText objects,
            # so we first ensure this object behaves like a Field
            if not hasattr(field, "name"):
                continue

            field_name = field.name
            field_value = field.text.value

            # Store reference designators (R1, C5, U2, etc.)
            if field_name == "Reference":
                reference_by_id[footprint.id.value] = field_value

            # Store component values (10k, 100nF, STM32, etc.)
            elif field_name == "Value":
                value_by_id[footprint.id.value] = field_value


    # Final structured component list
    components = []


    # Merge reference + value data using footprint UUID
    for component_id in value_by_id:

        component_data = {
            "id": component_id,
            "reference": reference_by_id.get(component_id),
            "value": value_by_id[component_id],
        }

        components.append(component_data)

    passiveReferences = ["R", "C", "D"]
    passiveComponents = []
    for component in components:
        if component["reference"][0] not in passiveReferences:
            print('Removed:',component["reference"])
        else:
            passiveComponents.append(component)
            print('Kept:',component["reference"])


    # Export extracted component data to JSON
    with open("components.json", "w") as output_file:

        json.dump(
            passiveComponents,
            output_file,
            indent=4
        )


    print(f"Exported {len(components)} components.")

if __name__=="__main__":
    UpdateBoardComponents()
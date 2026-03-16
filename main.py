import argparse
import json
import logging
from decimal import Decimal
from dataclasses import dataclass
from functools import cached_property

class Config:
    DESCRIPTION = """
Mounjaro injection simple calculator app.\n\n
Converts Mounjaro doses from higher‑strength pens and reports equivalent draw volumes for cost‑efficient dosing.
    """
    ARGS_DESC = {
        "interactive": "Interactive mode",
        "strength": "Pen strength (mg)",
        "dose": "Desired dose (mg)",
        "extra_dose": "Use extra dose?",
        "cost": "Pen cost (optional)",
        "output": "Stdout format, pretty print or json structure print",
        "verbose": "Verbose mode, debug mode script prints data on each step"
    }
    VALIDATOR_MESSAGES = {
        "presence": "must be present",
        "inclusion": "must be one of:",
        "smaller_or_equal": "must be smaller or equal then"
    }
    OUTPUT_FORMATS = ["print", "json"]
    AVAILABLE_PENS = {2.5, 5, 7.5, 10, 12.5, 15}
    # This reflects the dosage quantity indicated by the manufacturer per one injection pen
    DOSES_PER_PEN = 4
    # The amount clicks per one full dose, e.g., pen strength 5mg 60 clicks = 5mg injection
    CLICKS_PER_DOSE = 60
    # The amount clicks per 1 ml
    CLICKS_PER_ONE_ML = 100
    # The amount extra doses in a pen
    EXTRA_DOSES_PER_PEN = 1
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

@dataclass
class InputData:
    strength: Decimal
    dose: Decimal
    extra_dose: bool
    cost: Decimal
    output: str
    verbose: bool

@dataclass
class DesiredDoseData:
    clicks: Decimal
    doses_count: int
    injection_volume: Decimal

# Parses input arguments and returns InputData object
class Parser:
    def __init__(self):
        self.parser = argparse.ArgumentParser(
            description=Config.DESCRIPTION,
            formatter_class=argparse.RawDescriptionHelpFormatter
        )
        self.args = None

    def call(self):
        self._parse_inline_args()

        if self.args.interactive:
            return self._take_screen_data()
        else:
            # Only set InputData for specific fields
            fields = {"strength", "dose", "extra_dose", "cost", "output", "verbose"}
            # Iterate over args in Namespace to retrieve only desired ones and then pass them as class arguments
            return InputData(**{key: value for key, value in vars(self.args).items() if key in fields})

    def _parse_inline_args(self):
        self.parser.add_argument("-i", "--interactive", action="store_true", help=Config.ARGS_DESC["interactive"])
        self.parser.add_argument("-s", "--strength", type=Decimal, help=Config.ARGS_DESC["strength"])
        self.parser.add_argument("-d", "--dose", type=Decimal, help=Config.ARGS_DESC["dose"])
        self.parser.add_argument("-e", "--extra-dose", action="store_true", help=Config.ARGS_DESC["extra_dose"])
        self.parser.add_argument("-c", "--cost", type=Decimal, help=Config.ARGS_DESC["cost"])
        self.parser.add_argument("-o", "--output", type=str, choices=Config.OUTPUT_FORMATS, default="print", help=Config.ARGS_DESC["output"])
        self.parser.add_argument("-v", "--verbose", action="store_true", help=Config.ARGS_DESC["verbose"])
        self.args = self.parser.parse_args()

    def _take_screen_data(self):
        strength = self._parse_decimal(input(f"{Config.ARGS_DESC['strength']}: ") or self.args.strength)
        dose = self._parse_decimal(input(f"{Config.ARGS_DESC['dose']}: ") or self.args.dose)
        extra_dose_input = input(f"{Config.ARGS_DESC['extra_dose']} (y/n): ")
        extra_dose = extra_dose_input.strip().lower() == "y" if extra_dose_input != "" else self.args.extra_dose
        cost = self._parse_decimal(input(f"{Config.ARGS_DESC['cost']}: ") or self.args.cost)

        return InputData(strength, dose, extra_dose, cost, output=self.args.output, verbose=self.args.verbose)

    @staticmethod
    def _parse_decimal(string):
        return Decimal(string) if string else None

# Validates input data
class Validator:
    def __init__(self, input_data):
        self.input_data = input_data
        self.errors = []

    def validate(self):
        self._validate_strength()
        self._validate_dose()
        return not bool(self.errors)

    def print_pretty_errors(self):
        # This is just to show how to use while; in a real world scenario we shouldn't consume errors from class var
        while self.errors:
            error = self.errors.pop(0)
            print(f"{Config.RED}{error['message']}{Config.RESET}")

    def _validate_strength(self):
        if not self._is_present(self.input_data.strength):
            self._add_error("presence", "strength")
        elif not self._include(self.input_data.strength, Config.AVAILABLE_PENS):
            available = ", ".join(str(p) for p in sorted(Config.AVAILABLE_PENS))
            self._add_error("inclusion", "strength", available)

    def _validate_dose(self):
        if not self._is_present(self.input_data.dose):
            self._add_error("presence", "dose")
        elif self.input_data.dose > self.input_data.strength:
            self._add_error("smaller_or_equal", "dose", Config.ARGS_DESC["strength"].lower())

    def _add_error(self, check, key, suffix = None):
        self.errors.append(
            {
                "key": key,
                "message": f"{Config.ARGS_DESC[key]} {Config.VALIDATOR_MESSAGES[check]} {suffix if suffix else ''}".strip()
            }
        )

    @staticmethod
    def _is_present(value):
        return bool(value)

    @staticmethod
    def _include(value, available):
        return value in available

# Calculate how many clicks for a desired dose, doses count and injection volume for given pen strength
class DoseCalculator:
    def __init__(self, input_data):
        self.input_data = input_data

    def call(self):
        return DesiredDoseData(
            clicks=self._desired_dose_clicks,
            doses_count=self._desired_doses_in_pen,
            injection_volume=self._desired_injection_volume
        )

    # Counts how many desired doses are in one manufacturer dose
    @cached_property
    def _desired_doses_in_original_dose(self):
        return self.input_data.strength / self.input_data.dose

    # Counts how many clicks on selected pen strength to get a desire injection dose
    @cached_property
    def _desired_dose_clicks(self):
        return Config.CLICKS_PER_DOSE / self._desired_doses_in_original_dose

    # Counts how many desired doses are in one injection pen
    @cached_property
    def _desired_doses_in_pen(self):
        return self._desired_doses_in_original_dose * Config.DOSES_PER_PEN

    # The injection volume per desired dose
    @cached_property
    def _desired_injection_volume(self):
        return self._desired_dose_clicks / Config.CLICKS_PER_ONE_ML

# Calculate price per dose
class CostCalculator:
    def __init__(self, pen_cost, doses):
        self.pen_cost = pen_cost
        self.doses = doses

    def call(self):
        return self.pen_cost / self.doses

# Calculate how many extra doses per pen for desired dose
class ExtraDoseCalculator:
    def __init__(self, desired_clicks):
        self.desired_clicks = desired_clicks

    def call(self):
        return Config.EXTRA_DOSES_PER_PEN * Config.CLICKS_PER_DOSE / self.desired_clicks

class OutputFormatter:
    def __init__(self, input_data, calculated_data, extra_doses = None, dose_cost = None):
        self.input_data = input_data
        self.calculated_data = calculated_data
        self.extra_doses = extra_doses
        self.dose_cost = dose_cost

    def call(self):
        if self.input_data.output == "print":
            self._pretty_print()
        elif self.input_data.output == "json":
            self._json_print()
        else:
            raise ValueError("Invalid output format")

    @cached_property
    def data(self):
        return {
            "pen_strength": self.input_data.strength,
            "desired_dose": self.input_data.dose,
            "desired_dose_clicks": self.calculated_data.clicks,
            "injection_volume": self.calculated_data.injection_volume,
            "doses_count": self._doses_count(),
            "injection_cost": self.dose_cost,
            "extra_doses": self.extra_doses
        }

    def _pretty_print(self):
        print(f"""
Using a {Config.YELLOW}{Config.BOLD}{self.data['pen_strength']}mg{Config.RESET} Mounjaro pen, a {Config.BLUE}{Config.BOLD}{self.data['desired_dose']}mg{Config.RESET} dose equals:\n
{Config.GREEN}{Config.BOLD}{self.data['desired_dose_clicks']} clicks{Config.RESET}\n
Volume: {Config.BOLD}{self.data['injection_volume']}ml{Config.RESET}
There is {Config.BOLD}{self.data['doses_count']} doses{Config.RESET} available""")
        if self.data['extra_doses']:
            print(f"The above amount includes {Config.BOLD}{Config.BLUE}{self.data['extra_doses']} extra doses{Config.RESET}")
        if self.data['injection_cost']:
            print(f"Cost {Config.BOLD}{self.data['injection_cost']}{Config.RESET} per injection")

    def _json_print(self):
        print(json.dumps(self.data, indent=2, default=str))

    def _doses_count(self):
        doses = self.calculated_data.doses_count
        if self.extra_doses:
            doses += self.extra_doses
        return doses

def main():
    # Parse inline arguments or take screen input from user when interactive mode selected
    input_data = Parser().call()
    logging.basicConfig(level=logging.DEBUG if input_data.verbose else logging.INFO)
    logger = logging.getLogger(__name__)
    logger.debug("Input data parsed")
    logger.debug(input_data)

    # If data aren't correct, end a script here and show error messages
    validator = Validator(input_data)
    if not validator.validate():
        logger.debug("Validation failed")
        logger.debug(validator.errors)
        validator.print_pretty_errors()
        return

    # Calculate dosage
    calculated_data = DoseCalculator(input_data).call()
    logger.debug("Data calculated")
    logger.debug(calculated_data)

    # Calculate extra doses
    extra_doses = ExtraDoseCalculator(calculated_data.clicks).call() if input_data.extra_dose else None
    logger.debug("Extra dose calculated")
    logger.debug(extra_doses)

    # If pen cost data present calculate dose cost
    dose_cost = CostCalculator(input_data.cost, calculated_data.doses_count).call() if input_data.cost else None
    logger.debug("Dose cost calculated")
    logger.debug(dose_cost)
    logger.debug(f"Output formatting using: {input_data.output}")

    # End a script with a pretty output message or structurized data
    OutputFormatter(input_data, calculated_data, extra_doses, dose_cost).call()

if __name__ == '__main__':
    main()

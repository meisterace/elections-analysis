import random
from flask_jwt_extended import create_access_token


char_nums = {
    '0': 0, '1': 1, '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7,
    '8': 8, '9': 9, 'A': 10, 'B': 11, 'C': 12, 'D': 13, 'E': 14,
    'F': 15, 'G': 16, 'H': 17, 'I': 18, 'J': 19, 'K': 20, 'L': 21,
    'M': 22, 'N': 23, 'O': 24, 'P': 25, 'Q': 26, 'R': 27, 'S': 28,
    'T': 29, 'U': 30, 'V': 31, 'W': 32, 'X': 33, 'Y': 34, 'Z': 35
}


def get_access_token(secrete):
    return create_access_token(secrete)


def generate_base_number(length):
    """Generate the first 'length' digits randomly."""
    return [random.randint(0, 9) for _ in range(length)]


def luhn_checksum(number):
    """Calculate the Luhn checksum digit for a given number."""

    def digits_of(n):
        return [int(d) for d in str(n)]

    digits = digits_of(number)
    odd_digits = digits[-1::-2]  # Digits from right, stepping 2 (odd positions)
    even_digits = digits[-2::-2]  # Digits from right, stepping 2 (even positions)

    checksum = sum(odd_digits)  # Sum of odd digits
    for d in even_digits:
        checksum += sum(digits_of(d * 2))  # Double each even digit and sum the result

    return checksum % 10


def str_to_num(iden):
    num = 0
    for char in iden:
        num += char_nums[char]
    return str(num)


def generate_pass_key(length=6, iden=''):
    """Generate a 12-digit number with a verifiable pattern using Luhn algorithm."""
    base_length = length - len(iden) - 1
    base_number = generate_base_number(base_length)  # Generate first 11 digits
    base_number_str = iden + ''.join(map(str, base_number))  # Convert list to string
    checksum_digit = luhn_checksum(str_to_num(base_number_str))

    if checksum_digit != 0:
        checksum_digit = 10 - checksum_digit  # Adjust checksum if necessary

    return f"{base_number_str}{checksum_digit}"


def validate_pass_key(number, length=6):
    """Validate a 12-digit number using Luhn's algorithm."""
    if len(str(number)) != length:
        return False  # Invalid if it's not 12 digits

    # Split the number into the first 11 digits and the check digit (12th)
    base_number = int(str_to_num(str(number)[:-1]))  # First 11 digits
    check_digit = int(str_to_num(str(number)[-1]))  # Last (12th) digit

    # Calculate the checksum for the first 11 digits
    calculated_checksum = luhn_checksum(base_number)

    # If the calculated checksum is not 0, we subtract it from 10 to get the correct check digit
    if calculated_checksum != 0:
        calculated_checksum = 10 - calculated_checksum

    # Compare the calculated checksum with the provided check digit
    return calculated_checksum == check_digit


if __name__ == '__main__':
    pass_key = generate_pass_key(iden='MJ')
    print(f"Generated 4-digit number: {pass_key}")
    print(f"Generated 4-digit number: {validate_pass_key('MJ1683')}")


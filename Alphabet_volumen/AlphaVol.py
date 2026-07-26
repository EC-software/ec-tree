import os
import string


def calculate_folder_sizes(root_dir):
    """
    Walks through root_dir and calculates the total byte volume
    for all subdirectories starting with letters A-Z.

    Returns:
        tuple: (dict of totals, grand_total_bytes)
    """
    # Initialize a dictionary for A-Z with 0 bytes
    totals = {letter: 0 for letter in string.ascii_uppercase}
    grand_total = 0

    if not os.path.exists(root_dir):
        print(f"Error: Directory '{root_dir}' not found.")
        return totals, 0

    print(f"Scanning '{root_dir}'...")

    # First pass: Calculate sizes
    for dirpath, dirnames, filenames in os.walk(root_dir):
        current_dir_name = os.path.basename(dirpath)

        # Check if the current folder name starts with A-Z
        if len(current_dir_name) > 0 and current_dir_name[0].upper() in string.ascii_uppercase:
            target_letter = current_dir_name[0].upper()

            current_folder_size = 0
            for filename in filenames:
                try:
                    file_path = os.path.join(dirpath, filename)
                    if os.path.isfile(file_path):
                        current_folder_size += os.path.getsize(file_path)
                except (OSError, FileNotFoundError):
                    continue

            totals[target_letter] += current_folder_size
            grand_total += current_folder_size

    return totals, grand_total


def format_bytes(size_bytes):
    """Formats bytes into a human-readable string."""
    if size_bytes == 0:
        return "0 B"
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"


if __name__ == "__main__":
    root_folder = "/media/veracrypt3/KLMNOPQ"

    totals, grand_total = calculate_folder_sizes(root_folder)

    if grand_total == 0:
        print("No files found in matching folders.")
    else:
        print("\n--- Total Volume by Folder Name Prefix ---")
        # Header with new % column
        print(f"{'Letter':<8} | {'Total Bytes':<15} | {'Human Readable':<12} | {'Percentage':<10}")
        print("-" * 55)

        # Sort by size descending for better readability, or keep alphabetical
        # Here we keep alphabetical order as per original request
        for letter in string.ascii_uppercase:
            size = totals[letter]
            if size > 0:
                percentage = (size / grand_total) * 100
                print(f"{letter:<8} | {size:<15,} | {format_bytes(size):<12} | {percentage:>6.2f}%")

        print("-" * 55)
        print(f"{'TOTAL':<8} | {grand_total:<15,} | {format_bytes(grand_total):<12} | {'100.00%':<10}")

        # Optional: List letters with 0 volume
        empty_letters = [l for l, s in totals.items() if s == 0]
        if empty_letters:
            print(f"\nNote: No data found for folders starting with: {', '.join(empty_letters)}")
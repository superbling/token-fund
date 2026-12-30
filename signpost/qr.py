"""A QR code for a web address of up to 106 bytes, without any library, since a certificate is drawn wherever this runs.

Versions 1 to 5 at the lowest level of error correction: one block, one alignment mark, nothing to interleave.
"""

ROOM = {1: (19, 7), 2: (34, 10), 3: (55, 15), 4: (80, 20), 5: (108, 26)}  # version: bytes of data, bytes to correct errors with
MASKS = (lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3, lambda r, c: (r // 2 + c // 3) % 2,
         lambda r, c: r * c % 2 + r * c % 3, lambda r, c: (r * c % 2 + r * c % 3) % 2, lambda r, c: ((r + c) % 2 + r * c % 3) % 2)

POWERS = [1]
for _ in range(254):
    POWERS.append(POWERS[-1] << 1 ^ (0x11D if POWERS[-1] & 128 else 0))
LOGS = {power: index for index, power in enumerate(POWERS)}


def times(a, b):
    return POWERS[(LOGS[a] + LOGS[b]) % 255] if a and b else 0


def correction(data, count):
    """What is left of the data divided by the Reed-Solomon generator."""
    generator = [1]
    for index in range(count):
        generator = [a ^ b for a, b in zip([*generator, 0], [0, *(times(g, POWERS[index]) for g in generator)])]
    rest = [*data, *[0] * count]
    for index in range(len(data)):
        lead = rest[index]
        for place, factor in enumerate(generator):
            rest[index + place] ^= times(factor, lead)
    return rest[-count:]


def stream(words):
    """The version it takes, and every bit in the order it is laid out."""
    data = words.encode("utf-8")
    version = next((version for version, (room, _) in ROOM.items() if len(data) + 2 <= room), None)
    if not version:
        raise ValueError(f"too long for this kind of code: {words}")
    room, count = ROOM[version]
    bits = f"0100{len(data):08b}" + "".join(f"{byte:08b}" for byte in data) + "0000"
    filled = [int(bits[start:start + 8], 2) for start in range(0, len(bits), 8)]
    filled += [(0xEC, 0x11)[index % 2] for index in range(room - len(filled))]
    return version, [byte >> shift & 1 for byte in filled + correction(filled, count) for shift in range(7, -1, -1)]


def marks(version):
    """The parts that are the same in every code of a size, and None where the data goes."""
    side = 17 + 4 * version
    grid = [[None] * side for _ in range(side)]
    for top, left in ((0, 0), (0, side - 7), (side - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= top + r < side and 0 <= left + c < side:
                    ring = max(abs(r - 3), abs(c - 3))
                    grid[top + r][left + c] = int(ring in (0, 1, 3))
    if version > 1:
        for r in range(-2, 3):
            for c in range(-2, 3):
                grid[side - 7 + r][side - 7 + c] = int(max(abs(r), abs(c)) != 1)
    for index in range(8, side - 8):
        grid[6][index] = grid[index][6] = 1 - index % 2
    return grid


def described(grid, mask):
    """Write down, twice, which level and mask this is."""
    side, rest = len(grid), (8 | mask) << 10
    for shift in range(4, -1, -1):
        rest ^= (0x537 << shift) * (rest >> shift + 10 & 1)
    bits = ((8 | mask) << 10 | rest) ^ 0x5412
    first = [(row, 8) for row in (0, 1, 2, 3, 4, 5, 7, 8)] + [(8, column) for column in (7, 5, 4, 3, 2, 1, 0)]
    second = [(8, side - 1 - index) for index in range(8)] + [(side - 7 + index, 8) for index in range(7)]
    for places in (first, second):
        for index, (r, c) in enumerate(places):
            grid[r][c] = bits >> index & 1
    grid[side - 8][8] = 1
    return grid


def path(grid):
    """The free places, in columns of two from the right, up and down in turn."""
    side, up = len(grid), True
    for right in (column for column in range(side - 1, 0, -1) if column != 6 and (column % 2 == 0) == (column > 6)):
        for row in range(side - 1, -1, -1) if up else range(side):
            for column in (right, right - 1):
                if grid[row][column] is None:
                    yield row, column
        up = not up


def unrest(grid):
    """How hard it is to read: long runs of one color, and blocks of it."""
    lines = ["".join(map(str, line)) for line in (*grid, *zip(*grid))]
    runs = sum(len(run) - 2 for line in lines for run in line.replace("01", "0 1").replace("10", "1 0").split() if len(run) >= 5)
    return runs + 3 * sum(grid[r][c] == grid[r][c + 1] == grid[r + 1][c] == grid[r + 1][c + 1] for r in range(len(grid) - 1) for c in range(len(grid) - 1))


def modules(words):
    """Rows of 0 and 1, without the white border."""
    version, bits = stream(words)
    made = []
    for mask, spares in enumerate(MASKS):
        grid = described(marks(version), mask)
        for index, (r, c) in enumerate(list(path(grid))):
            grid[r][c] = (bits[index] if index < len(bits) else 0) ^ (spares(r, c) == 0)
        made.append(grid)
    return min(made, key=unrest)

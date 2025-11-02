from efs2 import *
import struct

def detect_block_size(input_file):
    print("Starting block size detection. It will fail if the input file does not contain EFS2.")
    in_file = open(input_file, "rb")
    while (chunk := in_file.read(0x200)):
        if chunk[0x8:0x10] != b"EFSSuper":
            continue
        
        block_size, page_size = struct.unpack_from('<II', chunk, 0x10)
        
        return block_size * page_size
        
    raise ValueError("Failed to detect the block size.")

if __name__ == "__main__":
    import argparse
    import os

    def intorhex(d):
        try:
            return int(d)

        except ValueError:
            return int(d, 16)

    ap = argparse.ArgumentParser("QC dump partition splitter")
    ap.add_argument("in_filename", help="Source file")
    ap.add_argument("out_folder", help="Destination folder")
    ap.add_argument("-b", "--block_size", type=intorhex, default=None,
        help=("Block size (0x4000 for 512 bytes, 0x20000 for 2k bytes). "
             "If omitted, the block size will be detected automatically.")
    )

    args = ap.parse_args()
    partTable = None

    in_file = open(args.in_filename, "rb")
    os.makedirs(args.out_folder, exist_ok=True)
    
    block_size = args.block_size or detect_block_size(args.in_filename)
    print("block_size:", hex(block_size))

    while (chunk := in_file.read(block_size)):
        try:
            if chunk[0x200:0x208] == b"\xAA\x73\xEE\x55\xDB\xBD\x5E\xE3":
                partTable = PartitionTable(chunk[0x200:], block_size)
                break

            elif chunk[0x800:0x808] == b"\xAA\x73\xEE\x55\xDB\xBD\x5E\xE3":
                partTable = PartitionTable(chunk[0x800:], block_size)
                break

            elif chunk[0x1000:0x1008] == b"\xAA\x73\xEE\x55\xDB\xBD\x5E\xE3":
                partTable = PartitionTable(chunk[0x1000:], block_size)
                break
        except Exception as e:
            print(f"Skipped {hex(in_file.tell())}: {e}")
    else:
        raise ValueError("Failed to detect a partition table.")

    for p in partTable.partitions:
        in_file.seek(p.start)
        size = p.length if p.length >= 0 else None
        
        if p.name in ["EFS2", "EFS2APPS"] and size is None:
            data = in_file.read()
            size = compute_efs2_size(data)
            data = data[:size]
            
        else:
            data = in_file.read(size)
        
        open(os.path.join(args.out_folder, f"{p.name}.bin"), "wb").write(data)
        print(f"Saved {p.name}.bin (start: {hex(p.start)} size: {hex(size)})")

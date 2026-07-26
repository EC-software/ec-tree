
""" Based on Dir A, find any file that are missing, different size og
different age, in dir B """


import os
import pathlib
import shutil

# Set the directory you want to start from
DIRA = r"//media/veracrypt2/NEWS_1/"
DIRB = r'/home/nas/.TMP/NEWS_1/'

for dirName, subdirList, fileList in os.walk(DIRA):
    fdn_a = os.path.join(DIRA, dirName)
    ##print(f"Found directory: {fdn}")
    if len(fileList) > 0:
        for fname in fileList:
            fil_status = 0 # No problem found
            ffn_a = os.path.join(fdn_a, fname)
            ffn_b = ffn_a.replace(DIRA, DIRB)
            # print(f"? {ffn_a} --> {ffn_b}")
            if not os.path.isfile(ffn_b):
                print(f"! File missing in B: {ffn_b}")
                fil_status += 1  # b/001
            else:  # file do exist
                if os.path.getsize(ffn_b) != os.path.getsize(ffn_a):
                    print(f"! Files diff. size : {ffn_a}")
                    fil_status += 2  # b/010
                # if os.path.getatime(ffn_b) != os.path.getatime(ffn_a):
                #     print(f"! Files diff. time : {ffn_a}")
                #     fil_status += 4  # b/100
            if 0 < fil_status < 4:
                print(f"#       try copy {ffn_a} --> {ffn_b}")
                # ToDo: Make sure out-dir exist...
                fdn_b = ffn_b.rsplit(os.path.sep, 1)[0]
                bol_dirb_exist = os.path.isdir(fdn_b)
                ##print(f"validate out-dir: {bol_dirb_exist} : {fdn_b}")
                if not bol_dirb_exist:
                    pathlib.Path(fdn_b).mkdir(parents=True, exist_ok=True)
                try:
                    shutil.copy2(ffn_a, ffn_b)  # copy2 preserves file time
                except OSError as e:
                    print(f"! OSError: {e}")
    else:
        pass # print(f" --- No files here: {fdn}")
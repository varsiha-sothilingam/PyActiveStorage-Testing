import os
import numpy as np
import sys
from activestorage.active import Active
import argparse
from time import perf_counter

S3_BUCKET = "bnl"

def test_s3_file(filename, variable, slice, maxThreads):
    """
    Run the test with parameterized file, variable, and slicing via s3
    """
    storage_options = {
        "anon": True,
        'client_kwargs': {'endpoint_url': "https://uor-aces-o.s3-ext.jc.rl.ac.uk"},  # final proxy
    }

    # Reductionist on Wacasoft (behind firewall)
    active_storage_url = "https://reductionist.jasmin.ac.uk/" 
    #active_storage_url = "https://wacasoft1.jasmin.ac.uk/"

    # Construct the URI using the passed filename
    test_file_uri = os.path.join(S3_BUCKET,filename)
    
    print(f"S3 Test file path: {test_file_uri}")
    print(f"Target Variable: {variable}")

    active = Active(
        test_file_uri, 
        variable, 
        interface_type="s3",
        storage_options=storage_options,
        active_storage_url=active_storage_url,
    )

    active._version = 2
    active._method = "max"
    active._max_threads = maxThreads
    start_time = perf_counter()
    result = active[slice:slice+100,0:85,0:144,0:192]
    end_time = perf_counter()
    time_elapsed = end_time - start_time
    print("Time elapsed: ",time_elapsed)
    #result = active.mean(axis=(1,2))[sample_slice]
    print("Confirm slice is", slice)   
    print("Result is", result)
    return result


def test_https_file(maxThreads, slice):
    """
    Run the test with parameterized file, variable, and slicing via https
    """
    active_storage_url = "https://reductionist.jasmin.ac.uk/"
    
    test_file_uri = "https://esgf.ceda.ac.uk/thredds/fileServer/esg_cmip6/CMIP6/AerChemMIP/MOHC/UKESM1-0-LL/ssp370SST-lowNTCF/r1i1p1f2/Amon/cl/gn/v20200420/cl_Amon_UKESM1-0-LL_ssp370SST-lowNTCF_r1i1p1f2_gn_205001-209912.nc"
    #test_file_uri="https://esgf.ceda.ac.uk/thredds/fileServer/esg_cmip6/CMIP6/CMIP/MOHC/HadGEM3-GC31-LL/piControl/r1i1p1f1/Amon/ta/gn/v20190628/ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc"
    
    active = Active(test_file_uri, ncvar="cl",  active_storage_url=active_storage_url)
    active._version = 2
    active._method = "max"
    active._max_threads = maxThreads
  
    #result = active[0:40, 0:1920, 0:30, 0:30][0]
    #dataset cl: 600, 85, 144, 192
    start_time = perf_counter()
    result = active[slice:slice+100,0:85,0:144,0:192]
    #result = active[slice:slice+100,0:19,0:144,0:192]
    end_time = perf_counter()
    time_elapsed = end_time - start_time
    print("Time elapsed: ",time_elapsed)
    print(result)

    return result


if __name__ == "__main__":

    #----------------------------------------------------
    #   s3 access
    #----------------------------------------------------

    # Check if we got the right number of arguments
    """
    if len(sys.argv) < 4:
        print("Usage: python script.py <file> <var> <slices_string>")
        sys.exit(1)

    target_file = sys.argv[1]
    target_var  = sys.argv[2]
    
    # Convert the string "(0,4,0,1,0,30,0,30)" back into slice objects
    # We split the string by commas and group them in pairs
    slice_data = [int(x) for x in sys.argv[3].strip("()").split(",")]
    active_slices = tuple(slice(slice_data[i], slice_data[i+1]) 
                          for i in range(0, len(slice_data), 2))

    final_result = test_s3_file(target_file, target_var, active_slices)
    """
    #----------------------------------------------------
    #  https access- don't bother with the runTesting.sh, just do it manually
    #----------------------------------------------------  

    parser = argparse.ArgumentParser(
        description="To add parser options for LOTUS Batch submission"
    )

    parser.add_argument(
        "--maxThreads",
        nargs=1,          # exactly 3 values
        type=int,         # convert them to integers
        help="Value for maximum number of threads"
    )
    parser.add_argument(
        "--slice",
        nargs=1,          # exactly 3 values
        type=int,         # convert them to integers
        help="Value for maximum number of threads"
    )
    args = parser.parse_args()

    print(args.maxThreads[0], args.slice[0])

    test_https_file(args.maxThreads[0], args.slice[0])
    #test_s3_file("ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc", "ta", args.slice[0], args.maxThreads[0])
    #test_s3_file("cl_Amon_UKESM1-0-LL_ssp370SST-lowNTCF_r1i1p1f2_gn_205001-209912.nc", "cl", args.slice[0], args.maxThreads[0])

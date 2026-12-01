### runs bombcell pipeline for each session in specified session sets, saving results into the kilosort output folder.
### optionally can plot as you do it via breakpoint; I plan to write another function which loads and plots previous
### results, and this may be preferable for real work.

### external functions
from pathlib import Path
from itertools import product as combination_product

import numpy as np

import matplotlib
import matplotlib.pyplot as plt


from bombcell.plot_functions import plot_summary_data

### UnitMatch
import UnitMatchPy.bayes_functions as bf
import UnitMatchPy.utils as util
import UnitMatchPy.overlord as ov
import UnitMatchPy.save_utils as su
import UnitMatchPy.GUI as um_gui
import UnitMatchPy.assign_unique_id as aid
import UnitMatchPy.default_params as default_params
UNITMATCH_AVAILABLE = True


### internal functions
from neuropixels_chronic_spikesorting_Bizley.helpers.helpers_spikesorting_scripts import getSessionsWithinMap
from neuropixels_chronic_spikesorting_Bizley.run_bombcell_session import run_bombcell_session
from neuropixels_chronic_spikesorting_Bizley.sessionSetManagement.getSessionsWithinMapForSessionSet import getSessionsWithinMapForSessionSet
from generally_useful_functions_Bizley.getCorrectRecordingForRegion import getCorrectRecordingForRegion

import neuropixels_chronic_spikesorting_Bizley.all_VE_config as all_VE_config # this config file should be synced between all your VEs.

from neuropixels_chronic_spikesorting_Bizley.sessionSetManagement.gatherSessionSetListForFerret import gatherSessionSetListForFerret
from neuropixels_chronic_spikesorting_Bizley.sessionSetManagement.SpecifySessionSetParameters import SpecifySessionSetParameters

def main():
    # ### main arguments/constants
    skipIfAlreadyDone = False # not actually implemented yet. I should do it before I even commit this comment though.
    kilosort_version = 4
    reloadExistingResults = True # must be true, designed to be true.
    SaveUIDToCSV= True # works better, unnamed columns though.

    # Get default UnitMatch parameters
    um_param = default_params.get_default_param() # actual defaults, to be adjusted as needed.

    ### set up sessionSet loops, standard style
    recordingZones = gatherSessionSetListForFerret(all_VE_config.ferret) ### still doing one ferret at a time. Though there is potential to iterate them... Don't really see a good reason to do so.
    toIterate = list(combination_product([all_VE_config.ferret],recordingZones,all_VE_config.regionLabels)) ### this function seems nondeterministic?
    toIterate = sorted(toIterate,key=lambda tup: tup[2]) ### first sort by region
    toIterate = sorted(toIterate,key=lambda tup: tup[1]) ### then sort by session set.
    ### session set loop
    for ixixi,sessionSet in enumerate(toIterate):
        sessionSetParams = SpecifySessionSetParameters(sessionSet[0],sessionSet[1],sessionSet[2])
        NAS_SessionsWithinMap,Local_SessionsWithinMap = getSessionsWithinMapForSessionSet(sessionSetParams)
        actuallyUsedSessions = np.zeros(len(NAS_SessionsWithinMap),dtype='bool')
        errorFileName =  all_VE_config.output_folder / sessionSet[0] / sessionSet[1] / sessionSet[2] / "errorTrackingBombcellUnitmatch.txt"
        session_results = []
        ### session loop
        for i, (session,session_local) in enumerate(zip(NAS_SessionsWithinMap,Local_SessionsWithinMap)):
            session_name = session.name
            ## here, add anything to sessionSetParams you want to transfer into adjustParametersSessionSpecific for bombcell
            sessionSetParams['currentSession'] = session_name
            temp_session_configs = [{ ### session config code as expected by the UnitMatch/Bonbcell code. Keeps track for every session in the loop, although the code doesn't need that.
                            'name': [], ## session name
                            'ks_dir': [], ### points to where the spikesort results are, I believe.
                            'raw_file': [],
                            'meta_file': [],
                            'save_path': [],
                            'sessionSetParams':sessionSetParams, # added into the bombcell structure.
                            }] ### points to where you save the bombcell results, which ends up being the ks_dir

            if not i: # initialize
                session_configs = temp_session_configs
            else:
                session_configs = session_configs + temp_session_configs
            session_configs[i]["name"] = session_name
            print(f'Processing {session_name}')
            ### choose correct probe and load metadata
            imecFolderList = list(session.glob('*' + 'imec' + '*'))
            metaFileData,usedImro,NASprobeFolder = getCorrectRecordingForRegion(imecFolderList,sessionSetParams['channel_map_to_use'],localData=False)
            if usedImro == None:
                pass # usedImro should be None if, for any reason, the channel map is not used in this session. In that case, we skip it.
                actuallyUsedSessions[i] = False ### should already be false but just for symmetry/clarity
            else:
                # if there is an imro file, we should fill out required paths.
                actuallyUsedSessions[i] = True
                local_probeFolder = list(session_local.glob('*' + usedImro[:-3]))
                local_probeFolder = local_probeFolder[0] / Path('catgt_CorrectedRaw')  # name of probe folder
                session_configs[i]["meta_file"] = list(local_probeFolder.glob('*.meta'))[0]
                session_configs[i]["raw_file"] = list(local_probeFolder.glob('*.bin'))[0]

                sorter_output_folder =  all_VE_config.output_folder / sessionSet[0] / sessionSet[1] / sessionSet[2] / session_name
                session_configs[i]["ks_dir"] = sorter_output_folder
                session_configs[i]["save_path"] = session_configs[i]["ks_dir"] ### As far as I can tell, this will always be the best place to save bombcell results.


            print(f"\n{'=' * 60}")
            print(f"SESSION {i + 1}/{len(Local_SessionsWithinMap)} {session_name}")
            print(f"{'=' * 60}")
            existing_results = session_configs[i]["save_path"] / "cluster_bc_unitType.tsv" ### the name cluster_bc_unitType is hardcoded within bombcell, so don't change it.
            if not(existing_results.exists()&skipIfAlreadyDone): ### also skips plotting. Imo, it should. Another function will load things to plot.
                try:
                    result,_ = run_bombcell_session(session_configs[i],kilosort_version,reloadExistingResults) # "result" is a dict with well named keys. template_waveforms also are what the name implies. Both are only used for plotting, within this code; actual results are saved within the function.
                    session_results.append(result)
                except:
                    raise ### comment this out if you want to move past errors.
                    # result = dict() ### make a blank dict
                    with open(errorFileName, "a") as f:
                        print('bombcell failed for ' + session_configs[i]['name'], file=f) # puts errors into a file so you can check them later.
                    pass


        pass
        # Set up paths from our BombCell results
        KS_dirs = [result['ks_dir'] for result in session_results]
        um_param['KS_dirs'] = KS_dirs

        try:
            wave_paths, unit_label_paths, channel_pos = util.paths_from_KS(KS_dirs)

            um_param = util.get_probe_geometry(channel_pos[0], um_param) ### channel_pos[0] is used to estimate the shank count, and so only the x axis is taken into account, and so our drift correction method is irrelevant. No worries.
            print("✅ UnitMatch paths configured successfully")
            UNITMATCH_READY = True

        except Exception as e:
            print(f"❌ Error setting up UnitMatch paths: {e}")
            print("   Make sure BombCell has been run and waveforms extracted")
            UNITMATCH_READY = False
        pass

        ### start proper unitmatch pipeline

        waveform, session_id, session_switch, within_session, good_units, um_param = util.load_good_waveforms(wave_paths, unit_label_paths,um_param,good_units_only=True)
        pass

        print(f"   ✅ Loaded {len(np.concatenate(good_units))} good units across {len(session_results)} sessions")
        print(f"   📏 Waveform shape: {waveform.shape} (units × time × channels)")

        # Create cluster info
        clus_info = {
            'good_units': good_units,  # modified to Good and MUA
            'session_switch': session_switch,
            'session_id': session_id,
            'original_ids': np.concatenate(good_units)
        }

        # Step 1: Extract waveform parameters
        print("🔍 Step 1: Extracting waveform features...")
        extracted_wave_properties = ov.extract_parameters(waveform, channel_pos, clus_info, um_param)

        print("   ✅ Extracted amplitude, spatial decay, and waveform features")
        # Steps 2-4: Calculate similarity metrics with drift correction
        print("📐 Steps 2-4: Computing similarity metrics and drift correction...")
        total_score, candidate_pairs, scores_to_include, predictors = ov.extract_metric_scores(extracted_wave_properties, session_switch, within_session, um_param, niter=2)
        print(f"   ✅ Found {np.sum(candidate_pairs)} candidate unit pairs")
        print(f"   📊 Metrics included: {list(scores_to_include.keys())}")

        # Step 5: Probability analysis using Naive Bayes
        print("🧮 Step 5: Calculating match probabilities...")

        # Set up priors
        prior_match = 1 - (um_param['n_expected_matches'] / um_param['n_units'] ** 2)
        priors = np.array([prior_match, 1 - prior_match])

        # Train Naive Bayes classifier
        labels = candidate_pairs.astype(int)
        cond = np.unique(labels)
        parameter_kernels = bf.get_parameter_kernels(scores_to_include, labels, cond, um_param, add_one=1)

        # Calculate match probabilities
        # probability = apply_naive_bayes_adjust_dtype(parameter_kernels, priors, predictors, um_param, cond,dtype="float16") ### a version of the apply_naive_bayes function that uses int16 because the factor of 4 makes a meaningful difference for my RAM usage
        probability = bf.apply_naive_bayes(parameter_kernels, priors, predictors, um_param, cond)
        output_prob_matrix = probability[:, 1].reshape(um_param['n_units'], um_param['n_units'])

        print(f"   ✅ Calculated probability matrix: {output_prob_matrix.shape}")
        print(f"   📈 Max probability: {np.max(output_prob_matrix):.3f}")
        print(f"   📊 Mean probability: {np.mean(output_prob_matrix):.3f}")

        #CREATING A LIST OF MATCHED UNITS NEW ID, ORIGINAL ID AND ORIGINAL POSITION IN THE LIST OF GOOD UNITS
        UIDs = aid.assign_unique_id(output_prob_matrix, um_param, clus_info)
        if SaveUIDToPickle:
            good_units_listified = clus_info["good_units"]
            for (ii,unit) in enumerate(good_units_listified):
                if type(unit) == list:
                    pass ### not fully certai this is right, but I ran into a case where I already seemed to have the list I wanted...
                else:
                    good_units_listified[ii] = unit.tolist()

            UIDs_with_labels = {'unique_id_liberal': UIDs[0].tolist(), ### need to convert to list because of multiple python versions.
                             'unique_id': UIDs[1].tolist(),
                                'unique_id_conservative': UIDs[2].tolist(),
                                'original_unique_id': UIDs[3].tolist(),
                                'good_units_listified': good_units_listified,
                                'KS_dirs': KS_dirs
                                }
            pickleFolder = all_VE_config.output_folder / sessionSet[0] / sessionSet[1] / sessionSet[2] /'FolderWithPickles'
            pickleFolder.mkdir(parents=True, exist_ok=True)

            UID_savepath_pickle = pickleFolder / Path('UIDs.pkl')
            with open(UID_savepath_pickle, 'wb') as f:
                pickle.dump(UIDs_with_labels, f)




        pass



if __name__ == '__main__':
    main()
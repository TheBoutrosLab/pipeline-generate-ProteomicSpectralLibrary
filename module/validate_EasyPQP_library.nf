/** Pass each EasyPQP library on only after checking its peptides and protein IDs. */
process validate_EasyPQP_library {
    container params.docker_image_easypqp
    containerOptions params.project_script_mount_options

    publishDir path: "${params.output_dir_base}/intermediate/EasyPQP/libraries/${fraction_id}",
        mode: 'copy'

    input:
        tuple val(fraction_id), path(library_tsv)
        path(peptide_tsv)

    output:
        tuple val(fraction_id), path(library_tsv), emit: library

    script:
        """
        set -euo pipefail
        python3 "${projectDir}/src/ValidateEasyPQPLibrary.py" \\
            --library "${library_tsv}" \\
            --peptide-tsv "${peptide_tsv}"
        """
}

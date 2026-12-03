// Short paraphrases for public readers; sources are linked in the expandable glossary.
export const researchTerminology = {
  mri: {
    label: 'MRI',
    description:
      'Magnetic resonance imaging uses magnetic fields and radiofrequency signals to produce images of internal structures.',
    source:
      'https://www.nibib.nih.gov/science-education/science-topics/magnetic-resonance-imaging-mri',
  },
  genotype: {
    label: 'Genotype',
    description:
      'The genetic variants recorded for an organism. A genotype category does not describe how much a gene is expressed.',
    source: 'https://www.genome.gov/genetics-glossary/genotype',
  },
  apoe: {
    label: 'APOE',
    description:
      'A gene encoding apolipoprotein E, which helps transport cholesterol and other fats. APOE44 and APOE44HN are separate recorded categories in this database.',
    source: 'https://medlineplus.gov/genetics/gene/apoe/',
  },
  hn: {
    label: 'Humanized NOS2 (HN)',
    description:
      'In these mouse models, the mouse Nos2 gene is replaced by human NOS2. HN is part of the recorded genotype; it is not interchangeable with an APOE category without HN.',
    source: 'https://doi.org/10.3389/fninf.2019.00072',
  },
  vivo: {
    label: 'In vivo and ex vivo',
    description:
      'In vivo imaging is performed in a living animal. Ex vivo imaging is performed on tissue outside the living animal, such as a prepared brain specimen.',
    source: 'https://doi.org/10.1016/j.mri.2019.03.022',
  },
  t1weighted: {
    label: 'T1-weighted imaging',
    description:
      'MRI with contrast influenced by T1 relaxation. It is distinct from T1 mapping, which estimates relaxation times. Recorded T1 and T1 Map categories are preserved separately.',
    source: 'https://qmrlab.org/mooc/t1-mapping/',
  },
  ct: {
    label: 'CT',
    description:
      'Computed tomography uses X-rays to reconstruct cross-sectional images. CT and MRI are different imaging modalities; a CT record alone does not identify a cancer model.',
    source:
      'https://www.nibib.nih.gov/science-education/science-topics/computed-tomography-ct',
  },
  mwm: {
    label: 'Morris water maze (MWM)',
    description:
      'A behavioral task assessing spatial learning and memory through navigation to a platform in a pool. Trial measures can include swimming distance and time.',
    source: 'https://doi.org/10.3389/fninf.2019.00072',
  },
  nor: {
    label: 'Novel object recognition (NOR)',
    description:
      'A behavioral task that assesses recognition memory by comparing exploration of familiar and novel objects. Recorded stages can also include other behavioral conditions.',
    source: 'https://meshb.nlm.nih.gov/record/ui?ui=D000082563',
  },
  fc: {
    label: 'Fear conditioning (FC)',
    description:
      'An associative-learning task in which a context or cue is paired with an aversive stimulus. Freezing behavior is one recorded response.',
    source:
      'https://web.mousephenotype.org/impress/ProcedureInfo?action=list&procID=1026',
  },
  multimodal: {
    label: 'Multimodal research data',
    description:
      'Information from different measurement methods, such as imaging and behavioral testing. Availability and linkage must be checked for each animal.',
    source: 'https://sites.duke.edu/qial/',
  },
  fair: {
    label: 'FAIR data principles',
    description:
      'Guidelines for making data Findable, Accessible, Interoperable, and Reusable. Open access alone does not establish full FAIR compliance.',
    source: 'https://doi.org/10.1038/sdata.2016.18',
  },
  nifti: {
    label: 'NIfTI',
    description:
      'A file format used to store imaging volumes and information about their spatial coordinates. Files ending in .nii.gz are gzip-compressed NIfTI files.',
    source:
      'https://nifti.nimh.nih.gov/nifti-1/documentation/nifti1fields.html',
  },
  segmentation: {
    label: 'Segmentation',
    description:
      'An image that assigns labels to regions or structures. A voxel is one small three-dimensional element of an imaging volume.',
    source:
      'https://github.com/google/neuroglancer/blob/master/src/datasource/precomputed/volume.md',
  },
  diffusion: {
    label: 'Diffusion imaging',
    description:
      'MRI measurements sensitive to the movement of water within tissue. They can be used to investigate tissue microstructure.',
    source: 'https://www.ncbi.nlm.nih.gov/mesh/D038524',
  },
  fa: {
    label: 'Fractional anisotropy (FA)',
    description:
      'A diffusion MRI measurement describing how strongly estimated water diffusion varies with direction.',
    source: 'https://fsl.fmrib.ox.ac.uk/fsl/docs/diffusion/dtifit.html',
  },
  t1: {
    label: 'T1 mapping',
    description:
      'An MRI method that estimates T1 relaxation time: how quickly longitudinal magnetization recovers after excitation.',
    source: 'https://qmrlab.org/mooc/t1-mapping/',
  },
  neuroglancer: {
    label: 'Neuroglancer',
    description:
      'A browser-based viewer for three-dimensional imaging data and segmentation layers. It retrieves the image portions needed for the current view.',
    source: 'https://github.com/google/neuroglancer',
  },
  orientation: {
    label: 'Anatomical orientation',
    description:
      'The relationship between image axes and directions in the body. Sagittal, coronal, and axial labels require verified spatial orientation; thumbnail filenames alone do not establish it.',
    source: 'https://nipy.org/nibabel/image_orientation.html',
  },
} as const
export type ResearchTerm = keyof typeof researchTerminology

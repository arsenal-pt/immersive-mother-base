"""Activate a verified archive that was already allocated on the game's own volume.

Only the two directory-entry renames below can change game files. The caller owns
the source, records the prior completed transaction and supplies the rollback.
"""
from pathlib import Path


def activate(ops, archive, prepared, parked, stage, same_file):
    archive, prepared, parked = map(Path, (archive, prepared, parked))

    def require(ok, message):
        if not ok:
            raise RuntimeError(message)

    def current(path, identity, sha256):
        return (ops.exists(path) and same_file(ops.identity(path), identity)
                and ops.sha(path) == sha256 and same_file(ops.identity(path), identity))

    require(stage['status'] == 'STAGED_VERIFIED' and len({archive, prepared, parked}) == 3,
            'Expected three different transaction paths')
    ops.guard('activate-prepared')
    require(not ops.exists(parked) and stage['parentSHA'] != stage['candidateSHA'], 'Invalid original parking destination')
    require(stage['parentIdentity']['volume'] == stage['preparedIdentity']['volume'] == ops.identity(parked.parent)['volume'],
            'The prepared candidate and parked original must stay on the game volume')
    require(not same_file(stage['parentIdentity'],stage['preparedIdentity']), 'Prepared file aliases the original')
    require(current(archive,stage['parentIdentity'],stage['parentSHA']), 'Original archive changed')
    require(current(prepared,stage['preparedIdentity'],stage['candidateSHA']), 'Prepared archive changed')
    ops.protected_equal(stage['protected'])
    state={'status':'INSTALLING','stage':stage,'originalPhysical':str(parked),'candidatePhysical':str(prepared),
           'looseDone':[],'loosePlanned':[],'assetWorkMustRemainHeld':True,'nativeProof':False}
    ops.event(state)
    try:
        ops.guard('activate-prepared')
        require(same_file(ops.identity(archive),stage['parentIdentity']) and not ops.exists(parked),
                'Parent changed before parking')
        ops.rename(archive,parked)
        require(same_file(ops.identity(parked),stage['parentIdentity']), 'Original lost its physical identity')
        ops.event(state)
        ops.guard('activate-prepared')
        require(current(prepared,stage['preparedIdentity'],stage['candidateSHA']) and not ops.exists(archive),
                'Candidate changed before activation')
        ops.rename(prepared,archive)
        # On this NTFS volume an immediate reuse of 00.dat can inherit the
        # original name's creation time. Bind either exact timestamp to the
        # prepared file's volume, file ID, last write, size and full contents.
        placed=ops.identity(archive)
        inherited=dict(stage['preparedIdentity'],created100ns=stage['parentIdentity']['created100ns'])
        require(same_file(placed,stage['preparedIdentity']) or same_file(placed,inherited),
                'Activated file has an unexpected identity')
        require(current(archive,placed,stage['candidateSHA']), 'Activated file differs from the verified candidate')
        ops.protected_equal(stage['protected'])
        state.update(status='CANARY_ACTIVE',canaryIdentity=ops.identity(archive))
        ops.event(state)
        return state
    except BaseException as error:
        state.update(status='INSTALL_HOLD_RESTORE_REQUIRED',error=type(error).__name__+': '+str(error))
        ops.event(state)
        raise

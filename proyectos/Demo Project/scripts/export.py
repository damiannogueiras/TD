# demo
demo = op('/project1/Demo')
for c in demo.findChildren(tags = ['TDAbleton']):
	c.currentPage = c.customPages[0]
demo.op('abletonSong1').current = True

# sync'd
dats = [
'/project1/tdAbletonPackage/tdAbleton/TDAbletonExt',
'/project1/tdAbletonPackage/tdAbleton/TDAbletonCompBaseExt',
'/project1/tdAbletonPackage/tdAbleton/changes',
'/project1/tdAbletonPackage/tdAbleton/exporter/export',
'/project1/tdAbletonPackage/tdAbleton/comps/abletonTrack1/AbletonTrackExt',
'/project1/tdAbletonPackage/tdAbleton/comps/abletonChain1/AbletonTrackExt',
'/project1/tdAbletonPackage/tdAbleton/comps/abletonClipSlot1/AbletonTrackExt',
'/project1/tdAbletonPackage/tdAbleton/comps/abletonClipSlot1/AbletonClipSlotExt',
'/project1/tdAbletonPackage/tdAbleton/comps/abletonRack1/AbletonRackExt',
]
for d in dats:
	debug('clear', d)
	op(d).par.syncfile=False
	op(d).par.file = ''

# package
package = parent(3)
tdAbleton = parent(2)
tdAbleton.current = True
template = op('tdAbletonPackage')
package.currentPage = package.customPages[1]
tdAbleton.currentPage = package.op('tdAbleton').customPages[1]
tdAbleton.par.Toxsavebuild = app.build
tdAbleton.par.Toxsavebuild.default = app.build
for par in tdAbleton.customPars:
	if par.reset():
		print('reset par:', par.name)
package.par.Abletonliveinstall = 0
package.par.Abletonlivebuild = 0
package.op('tdAbleton/console/sentLines').clear()
exportPackage = op('/sys/quiet').copy(template)
exportPackage.copy(package)
exportPackage.save('../Palette/tdAbletonPackage.tox')
exportPackage.destroy()

#toe
ui.panes[2].owner = op('/project1/tdAbletonPackage')
ui.panes[2].showParameters = True
ui.panes[2].home()
ui.panes[1].showParameters = True
ui.panes[1].owner = op('/project1/Demo')
ui.panes[1].home()

# comps
parent(2).par.Updateabletoncomps.pulse()

def exportFinalize(dats):
	comps = parent(3).findChildren(depth=1, type=COMP, tags=['TDAbleton'])
	empty = op('empty')
	toxHelp = op('toxHelp')

	for c in comps:
		if c.name in ('abletonComp1'):
			continue
		print('export', c)
		c.currentPage = c.customPages[0]
		paletteTox = op('/sys/quiet').copy(empty)
		paletteTox.name = c.name[:-1]
		tox = paletteTox.copy(c)
		tox.nodeX = 0
		tox.nodeY = 0
		tox.name = paletteTox.name
		tox.par.Connect = True
		paletteTox.op('help').text = toxHelp[tox.name, 'help']
		paletteTox.save('../Palette/' + tox.name + '.tox')
		run(paletteTox.destroy, delayMilliSeconds = 3000)
		
	for d in dats:
		op(d).par.syncfile=True
		ext = 'txt' if d.endswith('changes') else 'py'
		op(d).par.file.expr="f'scripts/{me.name}." + ext + "'"
		print('restore externalization for', d)
	project.save()
		
	# reminder
	run("op.TDResources.op('popDialog').OpenDefault"
		"('Did you update TDA.py version? And DO NOT SAVE toe again!', 'Toxes Exported')",
		delayMilliSeconds=5000)
	
run(exportFinalize, dats, delayMilliSeconds=3000)

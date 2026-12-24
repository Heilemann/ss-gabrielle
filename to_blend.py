import bpy,sys
a=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=a[0]); s=bpy.context.scene
s.unit_settings.system='IMPERIAL'
for o in [o for o in bpy.data.objects if o.type=='MESH']:
    k=o.name.split(' / ')[0]; c=bpy.data.collections.get(k)
    if not c: c=bpy.data.collections.new(k); s.collection.children.link(c)
    w=o.matrix_world.copy(); o.parent=None; o.matrix_world=w
    for u in list(o.users_collection): u.objects.unlink(o)
    c.objects.link(o)
for o in [o for o in bpy.data.objects if o.type=='EMPTY']: bpy.data.objects.remove(o)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.file.pack_all()                  # the surfaces travel inside the file
for i in bpy.data.images: i.filepath = i.filepath_raw = '//textures/'+i.name
bpy.ops.wm.save_as_mainfile(filepath=a[1],compress=True); print('COLL',[c.name for c in bpy.data.collections],len(bpy.data.objects))

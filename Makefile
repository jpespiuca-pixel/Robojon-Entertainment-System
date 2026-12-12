DOCKER ?= docker
PYTHON ?= python3
BUILD_DIR ?= build
ISO := $(BUILD_DIR)/Robojon-Entertainment-System.iso

.PHONY: iso test run smoke smoke-uefi qemu
iso:
	$(DOCKER) build $(BUILD_FLAGS) -f image/Dockerfile --output type=local,dest="$(BUILD_DIR)" .
	cd "$(BUILD_DIR)" && sha256sum $(notdir $(ISO)) > $(notdir $(ISO)).sha256

test:
	SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy $(PYTHON) -m unittest discover -s tests -v

run:
	$(PYTHON) -m robojon --windowed

qemu:
	$(DOCKER) build -f scripts/Dockerfile.qemu -t robojon-qemu scripts

smoke smoke-uefi: qemu
	test -f $(ISO)
	mkdir -p "$(BUILD_DIR)/qa"
	$(DOCKER) run --rm --network none -v "$(CURDIR)/$(ISO):/live.iso:ro" \
	  -v "$(CURDIR)/$(BUILD_DIR)/qa:/out" robojon-qemu /live.iso --out /out \
	  $(if $(filter smoke-uefi,$@),--uefi,$(if $(filter --play,$(EXTRA)),--installer)) $(EXTRA)

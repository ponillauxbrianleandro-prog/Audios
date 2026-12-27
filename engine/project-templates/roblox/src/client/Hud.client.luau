--!strict
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local player = Players.LocalPlayer
local gui = Instance.new("ScreenGui")
gui.Name = "KernelHud"
gui.ResetOnSpawn = false

local button = Instance.new("TextButton")
button.Name = "BuyButton"
button.Size = UDim2.fromOffset(220, 56)
button.Position = UDim2.new(0.5, -110, 1, -90)
button.Text = "Mejorar"
button.Parent = gui

button.Activated:Connect(function()
	local remote = ReplicatedStorage:WaitForChild("Buy") :: RemoteEvent
	remote:FireServer()
end)

gui.Parent = player:WaitForChild("PlayerGui")
